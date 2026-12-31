import argparse
import json
import pickle
import sys
import tomllib
from pathlib import Path
from time import perf_counter

from threadpoolctl import threadpool_limits

from leadrank_model.schema import FEATURE_SETS

ML = Path(__file__).resolve().parents[1]
ROOT = ML.parent
sys.path.insert(0, str(ML / "src"))

from leadrank_training.ablation import matched_ablations  # noqa: E402
from leadrank_training.backtesting import expanding_folds  # noqa: E402
from leadrank_training.baselines import labels  # noqa: E402
from leadrank_training.calibration import METHODS, calibrated_probability, fit_calibrators  # noqa: E402
from leadrank_training.estimators import FAMILIES, Candidate, fit_candidate  # noqa: E402
from leadrank_training.fairness import group_review  # noqa: E402
from leadrank_training.metrics import Evaluation, evaluate, probability_metrics  # noqa: E402
from leadrank_training.quality import read_frozen_development  # noqa: E402
from leadrank_training.selection import choose_mapping, eligible, winner_key  # noqa: E402
from leadrank_training.source import ORDINAL, sha256  # noqa: E402
from leadrank_training.splits import write_new  # noqa: E402
from leadrank_training.tracking import environment, fingerprint, peak_rss_bytes, utc_now, write_json  # noqa: E402
from leadrank_training.tuning import backtest, describe  # noqa: E402
from leadrank_training.uncertainty import paired_difference  # noqa: E402


def search(folds, config, options, base, ledger) -> list[Candidate]:
    grid = options["search"]
    if set(grid) != set(FAMILIES):
        raise ValueError("Configure all four model families.")
    shortlisted = []
    for family in FAMILIES:
        # Each matched ablation consumes a configuration, even if its fit fails.
        planned = 2 * len(grid[family]) + 4 + (2 if family == "logistic" else 0)
        if not grid[family] or planned > options["max_configurations_per_family"]:
            raise ValueError(f"{family} exceeds its configuration budget.")
        for variant, fields in FEATURE_SETS.items():
            candidates = [
                Candidate(family, variant, fields, params, i)
                for i, params in enumerate(grid[family], start=1)
            ]
            successful = []
            for candidate in candidates:
                trial = backtest(
                    candidate,
                    folds,
                    config,
                    seed=base["seed"],
                    threads=options["threads"],
                    ledger=ledger,
                )
                if trial["status"] == "completed":
                    successful.append((trial["mean_precision"], candidate))
            if not successful:
                print(f"No successful fit for {family}/{variant}. See the run ledger.", flush=True)
                continue
            # max() retains the first declared configuration on an exact tie.
            _, winner = max(successful, key=lambda result: result[0])
            shortlisted.append(winner)
            for ablation in matched_ablations(winner):
                trial = backtest(
                    ablation,
                    folds,
                    config,
                    seed=base["seed"],
                    threads=options["threads"],
                    ledger=ledger,
                )
                if trial["status"] == "completed":
                    shortlisted.append(ablation)
            print(f"Completed training-only search for {family}/{variant}.", flush=True)
    return shortlisted


def review_validation(candidates, frames, config, options, base, ledger):
    training, calibration, validation = (
        frames[name] for name in ("training", "calibration", "validation")
    )
    y, ordinals = labels(validation), validation[ORDINAL].to_numpy()
    size, k = config.primary_batch_size, config.primary_k
    results, groups = {}, {}
    for candidate in candidates:
        name = candidate.name
        trial = {"phase": "validation", "candidate": describe(candidate)}
        ledger.append(trial)
        started = perf_counter()
        try:
            fitted = fit_candidate(
                candidate, training, seed=base["seed"], threads=options["threads"]
            )
            raw_calibration, _ = fitted.score(calibration)
            calibrators = fit_calibrators(raw_calibration, labels(calibration))
            scores, base_prob = fitted.score(validation)
            mappings = {}
            for method, calibrator in calibrators.items():
                probabilities = calibrated_probability(method, calibrator, scores, base_prob)
                mappings[method] = probability_metrics(y, scores, probabilities, config)
            method = choose_mapping(mappings)
            final_prob = calibrated_probability(method, calibrators[method], scores, base_prob)
            result = evaluate(y, scores, final_prob, ordinals, config, seed=base["seed"])
            batches = result["batches"][str(size)]["complete"]
            result["paired_vs_random_expectation"] = paired_difference(
                [batch[f"precision_at_{k}"] for batch in batches],
                [batch["prevalence"] for batch in batches],
                seed=base["seed"],
                draws=config.bootstrap_draws,
            )
            search_record = next(
                t for t in ledger if t["candidate"]["name"] == name and "fits" in t
            )
            results[name] = {
                "candidate": describe(candidate),
                "eligible": eligible(candidate.variant),
                "backtest_precision": search_record["mean_precision"],
                "calibrators": mappings,
                "mapping": method,
                "evaluation": result,
            }
            if candidate.variant in {"a", "a_no_age_marital"}:
                groups[name] = group_review(validation, scores, base_prob, batch_size=size, k=k)
            trial.update(
                status="completed",
                fit_rows=len(training),
                calibration_rows=len(calibration),
                evaluation_rows=len(validation),
            )
        except Exception as exc:
            trial.update(
                status="failed", exception_type=type(exc).__name__, diagnostic=str(exc)[:500]
            )
        trial["elapsed_seconds"] = round(perf_counter() - started, 6)
        trial["peak_rss_bytes"] = peak_rss_bytes()
    return results, groups


def freeze(output, result, frames, config, options, base, provenance):
    details = dict(result["candidate"])
    details.pop("name")
    details["fields"] = tuple(details["fields"])
    candidate = Candidate(**details)
    fitted = fit_candidate(
        candidate, frames["training"], seed=base["seed"], threads=options["threads"]
    )
    raw_calibration, _ = fitted.score(frames["calibration"])
    calibrators = fit_calibrators(raw_calibration, labels(frames["calibration"]))
    method = result["mapping"]
    bundle = {"fitted": fitted, "method": method, "calibrator": calibrators[method]}
    payload = pickle.dumps(bundle, protocol=pickle.HIGHEST_PROTOCOL)
    # Reload only the artifact generated by this process.
    reloaded = pickle.loads(payload)
    scores, uncalibrated = reloaded["fitted"].score(frames["validation"])
    probabilities = calibrated_probability(method, reloaded["calibrator"], scores, uncalibrated)
    repeated = evaluate(
        labels(frames["validation"]),
        scores,
        probabilities,
        frames["validation"][ORDINAL].to_numpy(),
        config,
        seed=base["seed"],
    )
    for name in ("batches", "whole_partition"):
        if repeated[name] != result["evaluation"][name]:
            raise RuntimeError("The selected candidate did not reproduce its validation metrics.")
    write_new(output / "candidate.pkl", payload)
    snapshot = {
        **provenance,
        "version": "leadrank-p3-v1",
        "candidate": result["candidate"],
        "mapping": method,
        "seed": base["seed"],
        "artifact_sha256": sha256(payload),
        "artifact_bytes": len(payload),
        "validation_primary": result["evaluation"]["primary_summary"],
        "validation_log_loss": result["evaluation"]["whole_partition"]["log_loss"],
        "serialized_validation_replay": "exact",
        "stage": "frozen_for_p4_development_rehearsal",
    }
    write_json(output / "freeze.json", snapshot)
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run P3 development model selection and calibration."
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/experiments/p3-models")
    args = parser.parse_args()
    output = args.output_dir
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Choose a new or empty output directory.")
    started = perf_counter()
    config_files = [
        ML / "configs" / name for name in ("p3.toml", "experiments.toml", "evaluation.toml")
    ]
    options, base, evaluation_options = [
        tomllib.loads(path.read_text(encoding="utf-8")) for path in config_files
    ]
    config = Evaluation(**evaluation_options)
    manifest = ML / "configs/split-manifest.json"
    from importlib.metadata import version

    provenance = {
        "code_sha256": fingerprint(
            ROOT,
            [
                Path(__file__).resolve(),
                *(ML / "src/leadrank_training").glob("*.py"),
                *(ROOT / "shared/src/leadrank_model").glob("*.py"),
            ],
        ),
        "config_sha256": fingerprint(ROOT, config_files),
        "lock_sha256": sha256((ML / "uv.lock").read_bytes()),
        "split_sha256": sha256(manifest.read_bytes()),
        "source_sha256": json.loads(manifest.read_bytes())["source"]["member_sha256"],
        "environment": environment(),
    }
    provenance["environment"]["packages"].update(
        {family: version(family) for family in ("catboost", "xgboost")}
    )
    ledger = []
    run = {
        **provenance,
        "started_utc": utc_now(),
        "search": options,
        "backtest": base,
        "evaluation": evaluation_options,
        "trials": ledger,
        "probability_mappings": METHODS,
    }
    try:
        frames = read_frozen_development(ROOT / "data/processed", manifest)
        folds = list(expanding_folds(frames["training"], **base["backtest"]))
        with threadpool_limits(limits=options["threads"]):
            candidates = search(folds, config, options, base, ledger)
            results, group_reports = review_validation(
                candidates, frames, config, options, base, ledger
            )
            pool = sorted((r for r in results.values() if r["eligible"]), key=winner_key)
            if not pool:
                raise RuntimeError("No operationally eligible model completed validation.")
            snapshot = freeze(output, pool[0], frames, config, options, base, provenance)
        report = {
            "candidates": results,
            "eligible_by_rank": [r["candidate"]["name"] for r in pool],
            "group_review_identity_probability": group_reports,
            "freeze": snapshot,
        }
        write_json(output / "metrics.json", report)
        run["status"] = "completed"
        print(f"Selected {snapshot['candidate']['name']} with {snapshot['mapping']} calibration.")
    except Exception as exc:
        run.update(status="failed", exception_type=type(exc).__name__)
        raise
    finally:
        run["elapsed_seconds"] = round(perf_counter() - started, 6)
        run["process_peak_rss_bytes"] = peak_rss_bytes()
        write_json(output / "run.json", run)


if __name__ == "__main__":
    main()
