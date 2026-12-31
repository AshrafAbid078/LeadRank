import argparse
import csv
import json
import sys
import tomllib
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from leadrank_model.bundle import load_model

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))

from leadrank_model.schema import SET_A  # noqa: E402
from leadrank_training.baselines import (  # noqa: E402
    fit_logistic,
    labels,
    predict_logistic,
    predict_random,
    random_permutation_summary,
)
from leadrank_training.metrics import Evaluation, evaluate  # noqa: E402
from leadrank_training.quality import read_frozen_development  # noqa: E402
from leadrank_training.source import COLUMNS, ORDINAL, sha256  # noqa: E402
from leadrank_training.tracking import environment, utc_now, write_json  # noqa: E402
from leadrank_training.uncertainty import paired_difference  # noqa: E402


def read_final(path: Path, partition: dict) -> pd.DataFrame:
    payload = path.read_bytes()
    if sha256(payload) != partition["sha256"]:
        raise ValueError("Final partition digest mismatch.")
    reader = csv.reader(StringIO(payload.decode("ascii")), delimiter=";", strict=True)
    if tuple(next(reader)) != (ORDINAL, *COLUMNS):
        raise ValueError("Final partition schema mismatch.")
    records = list(reader)
    if len(records) != partition["rows"] or any(
        len(row) != len(COLUMNS) + 1 or row[0] != str(partition["first_ordinal"] + i)
        for i, row in enumerate(records)
    ):
        raise ValueError("Final partition ordinal or record count mismatch.")
    frame = pd.DataFrame(records, columns=(ORDINAL, *COLUMNS)).astype({ORDINAL: int})
    labels(frame)
    return frame


def acquire_access(path: Path, preflight: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(
            {"status": "final_access_started", "started_utc": utc_now(), **preflight},
            handle,
            indent=2,
        )
        handle.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute the frozen P4.2 final evaluation once.")
    parser.add_argument("--holdout", type=Path, required=True)
    args = parser.parse_args()
    path = args.holdout.resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("Final evaluation data must be stored outside the workspace.")
    output = ROOT / "artifacts/experiments/p4-final"
    if output.exists() and any(output.iterdir()):
        raise ValueError("The final run directory already contains evidence.")
    release = ROOT / "artifacts/models/leadrank-v1"
    manifest = json.loads((release / "manifest.json").read_bytes())
    model = load_model(
        release / "model.json",
        expected_sha256=manifest["model_sha256"],
        expected_version=manifest["version"],
    )
    benchmark = json.loads((release / "benchmark.json").read_bytes())
    rehearsal = json.loads((release / "rehearsal.json").read_bytes())
    if not rehearsal["exact_ranks"] or benchmark["peak_process_bytes"] > 512 * 1024**2:
        raise ValueError("P4.1 must pass before final access.")
    split_path = ROOT / "ml/configs/split-manifest.json"
    split = json.loads(split_path.read_bytes())
    config_path = ROOT / "ml/configs/evaluation.toml"
    config = Evaluation(**tomllib.loads(config_path.read_text(encoding="utf-8")))
    baseline_options = tomllib.loads(
        (ROOT / "ml/configs/experiments.toml").read_text(encoding="utf-8")
    )
    training = read_frozen_development(ROOT / "data/processed", split_path)["training"]
    # Fit the declared P2 comparator before opening final labels.
    with threadpool_limits(limits=1):
        baseline = fit_logistic(training, SET_A, baseline_options["logistic"], 1729)
    preflight = {
        "authorization": "Owner requested complete full P4",
        "seed": 1729,
        "version": model.version,
        "model_sha256": manifest["model_sha256"],
        "split_sha256": sha256(split_path.read_bytes()),
        "evaluator_sha256": sha256(Path(__file__).read_bytes()),
        "evaluation_config_sha256": sha256(config_path.read_bytes()),
        "environment": environment(),
        "comparators": ["seeded_random", "p2_logistic_a"],
    }
    # This marker is outside the repository and persists even if evaluation fails.
    acquire_access(path.parent / "p4-final-access.json", preflight)
    try:
        final = read_final(path, split["partitions"]["final_test"])
        actual = labels(final)
        ids = final[ORDINAL].to_numpy()
        raw, probabilities = model.score(final[list(model.fields)].to_dict(orient="records"))
        random_raw, random_prob = predict_random(len(final), labels(training), 1729)
        baseline_raw, baseline_prob = predict_logistic(baseline, final, SET_A)
        candidates = {
            "frozen_model": (np.asarray(raw), np.asarray(probabilities)),
            "random": (random_raw, random_prob),
            "p2_logistic_a": (baseline_raw, baseline_prob),
        }
        results = {
            name: evaluate(actual, scores, prob, ids, config, seed=1729)
            for name, (scores, prob) in candidates.items()
        }
        size, k = str(config.primary_batch_size), config.primary_k
        batches = results["frozen_model"]["batches"][size]["complete"]
        proposed = [group[f"precision_at_{k}"] for group in batches]
        for comparator in ("random", "p2_logistic_a"):
            paired = [
                group[f"precision_at_{k}"]
                for group in results[comparator]["batches"][size]["complete"]
            ]
            results["frozen_model"][f"paired_vs_{comparator}"] = paired_difference(
                proposed, paired, seed=1729, draws=config.bootstrap_draws
            )
        results["frozen_model"]["paired_vs_random_expectation"] = paired_difference(
            proposed,
            [group["prevalence"] for group in batches],
            seed=1729,
            draws=config.bootstrap_draws,
        )
        report = {
            **preflight,
            "status": "completed",
            "completed_utc": utc_now(),
            "rows": len(final),
            "positives": int(actual.sum()),
            "random_permutations": random_permutation_summary(
                actual,
                batch_size=config.primary_batch_size,
                k=k,
                repetitions=config.random_repetitions,
                seed=1729,
            ),
            "models": results,
        }
        write_json(output / "metrics.json", report)
        write_json(
            path.parent / "p4-final-completed.json",
            {
                "completed_utc": report["completed_utc"],
                "metrics_sha256": sha256((output / "metrics.json").read_bytes()),
            },
        )
        print("One frozen final evaluation completed. Aggregate results saved.")
    except BaseException as exc:
        write_json(
            output / "incident.json",
            {"status": "interrupted", "exception_type": type(exc).__name__, **preflight},
        )
        raise


if __name__ == "__main__":
    main()
