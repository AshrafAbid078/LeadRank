import argparse
import json
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pandas as pd
from threadpoolctl import threadpool_limits

from leadrank_model.schema import FEATURE_SETS

ML_DIR = Path(__file__).resolve().parents[1]
ROOT = ML_DIR.parent
sys.path.insert(0, str(ML_DIR / "src"))

from leadrank_training.backtesting import expanding_folds  # noqa: E402
from leadrank_training.baselines import (  # noqa: E402
    fit_logistic,
    labels,
    predict_logistic,
    predict_random,
    random_permutation_summary,
)
from leadrank_training.metrics import Evaluation, evaluate  # noqa: E402
from leadrank_training.quality import read_frozen_development  # noqa: E402
from leadrank_training.source import ORDINAL, sha256  # noqa: E402
from leadrank_training.tracking import environment, fingerprint, peak_rss_bytes, utc_now, write_json  # noqa: E402
from leadrank_training.uncertainty import paired_difference  # noqa: E402


def source_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            check=False,
            text=True,
        )
    except FileNotFoundError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def span(frame: pd.DataFrame) -> dict:
    return {
        "rows": len(frame),
        "first_ordinal": int(frame[ORDINAL].iloc[0]),
        "last_ordinal": int(frame[ORDINAL].iloc[-1]),
    }


def run_slice(
    train: pd.DataFrame,
    evaluation: pd.DataFrame,
    name: str,
    options: dict,
    config: Evaluation,
    trials: list[dict],
) -> dict:
    seed = options["seed"]
    outcomes = labels(evaluation)
    train_labels = labels(train)
    ordinals = evaluation[ORDINAL].to_numpy()
    reports = {}
    candidates = {
        "random": (),
        **{f"logistic_{key}": FEATURE_SETS[key] for key in options["feature_sets"]},
    }
    for candidate, fields in candidates.items():
        trial = {
            "trial_id": f"{name}/{candidate}",
            "version": "p2-baseline-v1",
            "model": "random" if candidate == "random" else "logistic_regression",
            "fields": list(fields),
            "parameters": {} if candidate == "random" else options["logistic"],
            "seed": seed,
            "fit": span(train),
            "evaluation": span(evaluation),
            "started_utc": utc_now(),
        }
        start = perf_counter()
        try:
            if candidate == "random":
                scores, probabilities = predict_random(len(evaluation), train_labels, seed)
            else:
                model = fit_logistic(train, fields, options["logistic"], seed)
                scores, probabilities = predict_logistic(model, evaluation, fields)
            reports[candidate] = evaluate(
                outcomes, scores, probabilities, ordinals, config, seed=seed
            )
            trial["primary_precision"] = reports[candidate]["primary_summary"]
            trial["status"] = "completed"
        except Exception as exc:
            trial.update(status="failed", exception_type=type(exc).__name__)
            raise
        finally:
            trial["elapsed_seconds"] = round(perf_counter() - start, 6)
            trial["process_peak_rss_bytes"] = peak_rss_bytes()
            trials.append(trial)

    comparator = random_permutation_summary(
        outcomes,
        batch_size=config.primary_batch_size,
        k=config.primary_k,
        repetitions=config.random_repetitions,
        seed=seed,
    )
    if comparator is not None:
        key = f"precision_at_{config.primary_k}"
        for report in reports.values():
            values = [
                group[key]
                for group in report["batches"][str(config.primary_batch_size)]["complete"]
            ]
            report["paired_precision_vs_random_expectation"] = paired_difference(
                values, comparator["expected_by_group"], seed=seed, draws=config.bootstrap_draws
            )
    return {"models": reports, "random_reference": comparator}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the P2 development baselines.")
    parser.add_argument("--development-dir", type=Path, default=ROOT / "data/processed")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    run_id = datetime.now(UTC).strftime("p2-%Y%m%dT%H%M%S") + f"-{uuid4().hex[:8]}"
    output = args.output_dir or ROOT / "artifacts/experiments" / run_id
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Choose a new or empty output directory for this run.")
    full_path = ML_DIR / "configs/split-manifest.json"
    options = tomllib.loads((ML_DIR / "configs/experiments.toml").read_text(encoding="utf-8"))
    evaluation_options = tomllib.loads(
        (ML_DIR / "configs/evaluation.toml").read_text(encoding="utf-8")
    )
    config = Evaluation(**evaluation_options)
    manifest = json.loads(full_path.read_bytes())
    run = {
        "run_id": run_id,
        "started_utc": utc_now(),
        "version": "p2-baseline-v1",
        "commit": source_commit(),
        "code_sha256": fingerprint(
            ROOT,
            [
                Path(__file__).resolve(),
                *(ML_DIR / "src/leadrank_training").glob("*.py"),
                *(ROOT / "shared/src/leadrank_model").glob("*.py"),
            ],
        ),
        "lock_sha256": sha256((ML_DIR / "uv.lock").read_bytes()),
        "split_manifest_sha256": sha256(full_path.read_bytes()),
        "source_sha256": manifest["source"]["member_sha256"],
        "environment": environment(),
        "experiment_config": options,
        "evaluation_config": evaluation_options,
        "trials": [],
    }
    start = perf_counter()
    try:
        frames = read_frozen_development(args.development_dir, full_path)
        training, validation = frames["training"], frames["validation"]
        folds = expanding_folds(training, **options["backtest"])
        with threadpool_limits(limits=options["threads"]):
            fold_reports = [
                run_slice(fit, part, f"fold_{i}", options, config, run["trials"])
                for i, (fit, part) in enumerate(folds, start=1)
            ]
            validation_report = run_slice(
                training, validation, "validation", options, config, run["trials"]
            )
        metrics = {"folds": fold_reports, "validation": validation_report, "seed": options["seed"]}
        write_json(output / "metrics.json", metrics)
        run["status"] = "completed"
        run["metrics"] = "metrics.json"
        run["metrics_sha256"] = sha256((output / "metrics.json").read_bytes())
    except Exception as exc:
        run.update(status="failed", exception_type=type(exc).__name__)
        raise
    finally:
        run["elapsed_seconds"] = round(perf_counter() - start, 6)
        run["process_peak_rss_bytes"] = peak_rss_bytes()
        write_json(output / "run.json", run)
    print(f"P2 baseline results written to {output.name}.")


if __name__ == "__main__":
    main()
