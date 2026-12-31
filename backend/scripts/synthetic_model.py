"""Build a clearly labelled, synthetic-only serving fixture. Never fit on labels."""

import hashlib
import json
from pathlib import Path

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
