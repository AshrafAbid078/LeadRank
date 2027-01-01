"""Add aggregate monitoring references without changing the frozen P4 bundle.

Reads only the frozen training/calibration/validation development partitions.
Does not import training estimators, fit a model, or open final test labels.
"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))
from leadrank_model.bundle import load_model  # noqa: E402
from leadrank_model.monitoring import histogram  # noqa: E402
from leadrank_training.quality import read_frozen_development  # noqa: E402


def main() -> None:
    output = ROOT / "artifacts/models/leadrank-v1"
    manifest = json.loads((output / "manifest.json").read_bytes())
    model = load_model(
        output / "model.json",
        expected_sha256=manifest["model_sha256"],
        expected_version=manifest["version"],
    )
    frames = read_frozen_development(
        ROOT / "data/processed", ROOT / "ml/configs/split-manifest.json"
    )
    reference_payload = (output / "references.json").read_bytes()
    if hashlib.sha256(reference_payload).hexdigest() != manifest["files"]["references.json"]:
        raise ValueError("Frozen reference digest mismatch.")
    reference = json.loads(reference_payload)
    training = frames["training"]
    features = {}
    for field in model.fields:
        edges = reference["features"][field].get("quantile_edges")
        values = training[field].tolist()
        features[field] = {
            "edges": edges,
            "counts": histogram(values, field, edges),
            "missing": sum(not str(value).strip() for value in values),
            "unknown": sum(str(value).strip().lower() == "unknown" for value in values),
        }
    values = [
        {field: row[field] for field in model.fields}
        for row in frames["validation"].to_dict("records")
    ]
    scores = model.score(values)[0]
    edges = reference["validation_raw_score_edges"]
    data = {
        "format": "leadrank-monitoring-v1",
        "version": model.version,
        "model_sha256": manifest["model_sha256"],
        "training_rows": len(training),
        "validation_rows": len(scores),
        "features": features,
        "prediction": {"edges": edges, "counts": histogram(scores, "raw_score", edges)},
        "source_partitions": {
            name: json.loads((ROOT / "ml/configs/split-manifest.json").read_bytes())["partitions"][
                name
            ]["sha256"]
            for name in ("training", "validation")
        },
        "final_labels_accessed": False,
    }
    payload = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    # Explicit additive extension. Never rewrite manifest.json or model.json.
    (output / "monitoring-reference-v1.json").write_bytes(payload)
    docs = {
        "data_quality": "DATA_QUALITY_REPORT.md",
        "experiments": "EXPERIMENT_REPORT.md",
        "model_improvement": "MODEL_IMPROVEMENT_REPORT.md",
    }
    files = {"monitoring-reference-v1.json": hashlib.sha256(payload).hexdigest()}
    for key, source in docs.items():
        content = (ROOT / "docs" / source).read_bytes()
        name = key + ".md"
        (output / name).write_bytes(content)
        files[name] = hashlib.sha256(content).hexdigest()
    extension = {
        "format": "leadrank-monitoring-extension-v1",
        "version": model.version,
        "model_sha256": manifest["model_sha256"],
        "files": files,
    }
    (output / "monitoring-manifest.json").write_text(
        json.dumps(extension, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        "Monitoring extension prepared from development-only aggregates; frozen model and final evaluation unchanged."
    )


if __name__ == "__main__":
    main()
