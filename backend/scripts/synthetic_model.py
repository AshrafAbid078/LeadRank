"""Build a clearly labelled, synthetic-only serving fixture. Never fit on labels."""

import hashlib
import json
from pathlib import Path

from leadrank_model.monitoring import histogram
from leadrank_model.schema import CATEGORICAL_DOMAINS

FIELDS = ("job", "education", "default", "housing", "loan", "pdays", "previous", "poutcome")


def make_model(directory: Path) -> None:
    terms = {}
    for field in (*FIELDS, "pdays_never_contacted"):
        if field in CATEGORICAL_DOMAINS:
            terms[field] = {
                "kind": "category",
                "weights": {category: 0.0 for category in CATEGORICAL_DOMAINS[field]},
            }
        else:
            terms[field] = {
                "kind": "numeric",
                "impute": 0,
                "mean": 0,
                "scale": 1,
                "weight": 1 if field == "previous" else 0,
            }
    specification = {
        "format": "leadrank-linear-v1",
        "version": "synthetic-e2e-v1",
        "fields": FIELDS,
        "terms": terms,
        "intercept": -2,
        "calibration": {"slope": 1, "intercept": 0},
        "background_mean_terms": {field: 0 for field in FIELDS},
    }
    payload = json.dumps(specification, sort_keys=True).encode()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "model.json").write_bytes(payload)
    (directory / "manifest.json").write_text(
        json.dumps(
            {
                "version": specification["version"],
                "model_sha256": hashlib.sha256(payload).hexdigest(),
            }
        ),
        encoding="utf-8",
    )
    add_analytics_fixture(directory, specification, hashlib.sha256(payload).hexdigest())


def add_analytics_fixture(directory: Path, specification: dict, model_digest: str) -> None:
    """Small synthetic aggregate evidence, never represented as model measurements."""
    features = {}
    for field in FIELDS:
        edges = [0, 1, 2] if field == "previous" else [0, 7, 14] if field == "pdays" else None
        values = (
            [0, 1, 2, 2]
            if field == "previous"
            else [999, 999, 7, 14]
            if field == "pdays"
            else [CATEGORICAL_DOMAINS[field][0]] * 4
        )
        features[field] = {
            "edges": edges,
            "counts": histogram(values, field, edges),
            "missing": 0,
            "unknown": 0,
        }
    reference = {
        "format": "leadrank-monitoring-v1",
        "version": specification["version"],
        "synthetic": True,
        "training_rows": 4,
        "validation_rows": 4,
        "features": features,
        "prediction": {
            "edges": [-2, -1, 0],
            "counts": histogram([-2, -1, 0, 0], "raw_score", [-2, -1, 0]),
        },
    }
    files = {}
    for name, value in {
        "global-shap.json": {
            "synthetic": True,
            "units": "raw_log_odds",
            "rows": 4,
            "background_rows": 4,
            "method": "Synthetic browser fixture",
            "mean_absolute_shap": {field: 0.1 for field in FIELDS},
        },
        "evaluation.json": {
            "synthetic": True,
            "status": "Synthetic fixture; no accuracy claim",
            "rows": 4,
            "positives": 1,
            "models": {},
        },
    }.items():
        content = json.dumps(value).encode()
        (directory / name).write_bytes(content)
        files[name] = hashlib.sha256(content).hexdigest()
    for name in ["MODEL_CARD.md", "MODEL_EVALUATION.md"]:
        content = (
            "# Synthetic model evidence\n\nSynthetic browser fixture only. No production performance evidence.\n"
        ).encode()
        (directory / name).write_bytes(content)
        files[name] = hashlib.sha256(content).hexdigest()
    (directory / "manifest.json").write_text(
        json.dumps(
            {"version": specification["version"], "model_sha256": model_digest, "files": files}
        ),
        encoding="utf-8",
    )
    extension_files = {}
    for name, content in {
        "monitoring-reference-v1.json": json.dumps(reference).encode(),
        "data_quality.md": b"# Synthetic data quality\n\nFour synthetic reference rows, for browser tests only.\n",
        "experiments.md": b"# Synthetic experiment comparison\n\nNo training or measured experiment results.\n",
        "model_improvement.md": b"# Synthetic model improvement\n\nNo accuracy claim.\n",
    }.items():
        (directory / name).write_bytes(content)
        extension_files[name] = hashlib.sha256(content).hexdigest()
    (directory / "monitoring-manifest.json").write_text(
        json.dumps(
            {
                "version": specification["version"],
                "model_sha256": model_digest,
                "files": extension_files,
            }
        ),
        encoding="utf-8",
    )
