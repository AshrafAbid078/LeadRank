import json
from pathlib import Path
from shutil import copyfile

from .source import sha256


def publish_p4(root: Path) -> None:
    directory = root / "artifacts/models/leadrank-v1"
    final_path = root / "artifacts/experiments/p4-final/metrics.json"
    final = json.loads(final_path.read_bytes())
    frozen = final["models"]["frozen_model"]
    whole = frozen["whole_partition"]
    benchmark = json.loads((directory / "benchmark.json").read_bytes())
    rehearsal = json.loads((directory / "rehearsal.json").read_bytes())
    model = json.loads((directory / "model.json").read_bytes())
    expected_total = sum(
        group["rows"] * group["mean_probability"] for group in whole["calibration"] if group["rows"]
    )
    table = []
    for name, report in final["models"].items():
        primary, metrics = report["primary_summary"], report["whole_partition"]
        table.append(
            f"| {name} | {primary['mean']:.2%} | {primary['min']:.0%}–{primary['max']:.0%} | "
            f"{primary['ci95'][0]:.2%}–{primary['ci95'][1]:.2%} | "
            f"{metrics['average_precision']:.4f} | {metrics['roc_auc']:.4f} | "
            f"{metrics['brier']:.4f} | {metrics['log_loss']:.4f} |"
        )
    groups = frozen["batches"]["1000"]["complete"]
    batch_table = [
        f"| {i} | {g['first_ordinal']:,} | {g['positives']} | {g['precision_at_100']:.0%} | "
        f"{final['models']['random']['batches']['1000']['complete'][i - 1]['precision_at_100']:.0%} | "
        f"{g['prevalence']:.1%} |"
        for i, g in enumerate(groups, 1)
    ]
    macro = frozen["batches"]["1000"]["macro"]
    diff = frozen["paired_vs_random_expectation"]
    p2_diff = frozen["paired_vs_p2_logistic_a"]
    evaluation = f"""# P4 final model evaluation

One frozen evaluation completed at {final["completed_utc"]}. The final access marker and completion receipt are stored with the private holdout outside the repository. The evaluator created its exclusive marker before opening the final CSV. Subsequent execution is rejected. Publication and notebook execution use these saved aggregates.

## Final cohort and primary result

The final {final["rows"]:,} rows contain {final["positives"]:,} recorded subscriptions ({whole["prevalence"]:.2%}). Training had 4.81% and validation had 10.65%. Source order is preserved. This large change limits probability reliability and cross-period comparisons.

Six complete 1,000-row batches contribute to the primary mean. The final 179-row tail is reported separately. The frozen model selects 321 subscribers among 600 selected leads. Random expectation is 228.5 across those slots. The seeded random sample selects 217 and P2 selects 316.

| Candidate | Precision@100 | Batch range | 95% descriptive interval | Average precision | ROC-AUC | Brier | Log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(table)}

| Batch | First ordinal | Subscribers / 1,000 | Model P@100 | Seeded Random P@100 | Random expectation |
|---|---:|---:|---:|---:|---:|
{chr(10).join(batch_table)}

The model exceeded random expectation by {100 * diff["mean"]:.2f} percentage points (paired 95% interval {100 * diff["ci95"][0]:.2f} to {100 * diff["ci95"][1]:.2f}). Its difference against P2 was {100 * p2_diff["mean"]:.2f} points (interval {100 * p2_diff["ci95"][0]:.2f} to {100 * p2_diff["ci95"][1]:.2f}). Bootstrap resampled six group IDs jointly 10,000 times at seed 1729. Adjacent groups can be dependent. The first batch's model precision was below random expectation.

## Secondary measures and probability quality

Macro Precision@50 / @100 / @200 is {macro["precision_at_50"]["mean"]:.2%} / {macro["precision_at_100"]["mean"]:.2%} / {macro["precision_at_200"]["mean"]:.2%}. Macro Recall@100 is {macro["recall_at_100"]["mean"]:.2%} and Lift@100 is {macro["lift_at_100"]["mean"]:.3f}. Whole-partition F1 at 0.5 is {whole["f1"]:.4f}.

Precision@100 at batch sizes 500 and 2,000 is 48.33% and 55.00%. The whole-partition Top 100 precision is 62.00%. These settings use different calling capacities. In the 179-row tail there are 91 subscribers, with model Precision@100 of 55%, versus P2 57% and seeded Random 49%. Precision@200 is unavailable for this tail.

The probability sum over all final rows is {expected_total:.1f}, versus {final["positives"]:,} observed subscriptions. Mean predicted probability is {expected_total / final["rows"]:.2%}. Log loss is 0.9119 and Brier is 0.3010. These improve on the declared P2 and training-prevalence comparators while still showing substantial underprediction. Keep financial outputs labelled scenario estimates. A new pilot requires a fresh, independent validation of its probability estimates. Preserve this final result when planning future changes.

## Evidence

The private aggregate file `artifacts/experiments/p4-final/metrics.json` contains the calibration bins, all K metrics, robustness groups and random permutation summaries. The evaluation records the selected artifact digest, evaluator digest, split, configuration, environment and seed. Frozen input and selection are in the [P3 report](MODEL_IMPROVEMENT_REPORT.md). The [P4 notebook](../ml/notebooks/p4_final_evaluation.ipynb) visualizes the saved result.

Final metrics SHA-256 {sha256(final_path.read_bytes())}.
"""
    card = f"""# LeadRank model card · leadrank-v1

## Intended use and data

Prioritize anonymous bank marketing leads under a human manager's call capacity and budget. Scores estimate historical term-deposit subscription propensity. Financial figures are scenario estimates. Phone integration, lending eligibility and causal impact decisions are outside the model's intended use.

Training and evaluation use Moro, Rita and Cortez (2014), Bank Marketing, UCI DOI 10.24432/C5K306, CC BY 4.0. The source covers Portuguese bank campaigns from 2008–2010. Retain attribution when distributing derived summaries. [UCI dataset](https://archive.ics.uci.edu/dataset/222/bank+marketing)

## Model and inputs

Logistic Regression C=1, lbfgs, with training-only median imputation, scaling and one-hot category vocabularies. Sigmoid calibration was fitted on the separate 4,119-row calibration partition. The original 24,712-row training partition supplies all base estimator fits. Validation contains 6,178 rows. The final test contains 6,179 rows.

Inputs are {", ".join(model["fields"])}. Raw output is a log-odds score used for ordering. Sigmoid-mapped probability is summed once per unique customer for scenario estimates. Source fields duration and campaign, the target, identity and row order are excluded. Age and marital status were removed in the selected ablation. Valid categories unseen during training use the frozen encoder fallback.

## Evidence and limitations

Final mean Precision@100 was 53.50% versus 38.08% random expectation and 52.67% for P2, with six primary batches. Final ROC-AUC was 0.5496. The mean probability was {expected_total / final["rows"]:.2%} against a 38.45% observed subscription rate. Calling priority has measured lift in this sample while probability forecasts substantially underpredict. [Final evaluation](MODEL_EVALUATION.md)

Removing age and marital status does not establish fairness. The P3 60+ group remained disproportionately selected. Feature combinations can retain proxies, and original customers cannot be linked reliably across partitions. The historical data and temporal drift limit generalization. Performance for Bangladesh or a present-day bank requires local validation and governance review. [Group review](MODEL_IMPROVEMENT_REPORT.md)

## Explanations and operation

Exact interventional linear SHAP uses additive feature functions and an empirical background of 256 training rows at seed 1729. Encoded category and sentinel contributions are grouped back to their original field. Global mean absolute contributions use the first 512 validation rows. Base plus contributions reconstructs raw log odds within 1e-10. Correlation and the background choice affect interpretation. Explanations describe the model output and do not break down the calibrated percentage.

The portable JSON artifact is {rehearsal["artifact_bytes"]:,} bytes, verified by SHA-256 and version before loading. It uses Python and the shared package, with no executable serialization. A historical version mismatch returns unavailable. A new model requires an explicit version and independent evaluation. Reports and references accompany the artifact.

## Local resource rehearsal

With the FastAPI app loaded, the warm 10,000-row CSV parse, score, rank and JSON serialization runs took {", ".join(f"{run['total_seconds']:.3f}" for run in benchmark["warm_10k"])} seconds. The 50,000-row path overlapped with an individual explanation. Process peak was {benchmark["peak_process_bytes"] / 1024**2:.1f} MiB on the Windows development machine. This benchmark excludes database writes and network transfer. See the [release measurements](RELEASE_NOTES.md#observed-local-evidence) for the complete local request path. Hosted performance remains unverified.

Artifact SHA-256 {rehearsal["artifact_sha256"]}. Rehearsal checked all 35,009 development rows for numerical parity, exact ordering and 512 explanation reconstructions. A rollback requires retaining a prior reviewed artifact and its matching version.
"""
    for name, text in (("MODEL_EVALUATION.md", evaluation), ("MODEL_CARD.md", card)):
        (root / "docs" / name).write_text(text, encoding="utf-8")
    for source, name in (
        (final_path, "evaluation.json"),
        (root / "artifacts/reports/p1-quality.json", "data-quality.json"),
        (root / "artifacts/experiments/p3-models/metrics.json", "experiments.json"),
        (root / "docs/MODEL_CARD.md", "MODEL_CARD.md"),
        (root / "docs/MODEL_EVALUATION.md", "MODEL_EVALUATION.md"),
        (root / "ml/uv.lock", "training-uv.lock"),
        (root / "shared/uv.lock", "runtime-uv.lock"),
    ):
        copyfile(source, directory / name)
    receipt = json.loads((directory / "manifest.json").read_bytes())
    receipt["stage"] = "p4_complete"
    receipt["files"] = {
        file.name: sha256(file.read_bytes())
        for file in directory.iterdir()
        if file.is_file() and file.name != "manifest.json"
    }
    # Publication can be refreshed from saved aggregates without opening final rows.
    (directory / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
