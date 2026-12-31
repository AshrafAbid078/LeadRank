import json
import pickle
from pathlib import Path

import numpy as np

from leadrank_model.features import transformed_fields
from leadrank_model.pipeline import LinearModel

from .baselines import records
from .source import sha256
from .tracking import write_json


def load_frozen(directory: Path) -> tuple[dict, dict]:
    freeze = json.loads((directory / "freeze.json").read_bytes())
    payload = (directory / "candidate.pkl").read_bytes()
    if sha256(payload) != freeze["artifact_sha256"]:
        raise ValueError("Frozen P3 artifact mismatch.")
    # Only load the local artifact verified against the recorded P3 digest.
    return pickle.loads(payload), freeze


def export_linear(frozen: dict, freeze: dict, background: list[dict]) -> dict:
    fitted = frozen["fitted"]
    pipeline = fitted.estimator
    if fitted.candidate.family != "logistic" or frozen["method"] != "sigmoid":
        raise ValueError("This exporter supports the frozen logistic and sigmoid candidate.")
    transform = pipeline.named_steps["preprocessing"]
    logistic = pipeline.named_steps["model"]
    weights = logistic.coef_[0]
    columns = transformed_fields(fitted.candidate.fields)
    terms = {}
    for name, processor, indices in transform.transformers_:
        offset = transform.output_indices_[name].start
        if name == "numeric":
            imputer = processor.named_steps["impute"]
            scaler = processor.named_steps["scale"]
            for j, index in enumerate(indices):
                terms[columns[index]] = {
                    "kind": "numeric",
                    "impute": float(imputer.statistics_[j]),
                    "mean": float(scaler.mean_[j]),
                    "scale": float(scaler.scale_[j]),
                    "weight": float(weights[offset + j]),
                }
        elif name == "category":
            for categories, index in zip(processor.categories_, indices, strict=True):
                width = len(categories)
                terms[columns[index]] = {
                    "kind": "category",
                    "weights": dict(
                        zip(
                            map(str, categories),
                            map(float, weights[offset : offset + width]),
                            strict=True,
                        )
                    ),
                }
                offset += width
        elif name == "history":
            terms[columns[indices[0]]] = {
                "kind": "numeric",
                "impute": 0,
                "mean": 0,
                "scale": 1,
                "weight": float(weights[offset]),
            }
        else:
            raise ValueError("Unexpected preprocessing component.")
    calibrator = frozen["calibrator"]
    spec = {
        "format": "leadrank-linear-v1",
        "version": "leadrank-v1",
        "fields": list(fitted.candidate.fields),
        "class_order": [0, 1],
        "intercept": float(logistic.intercept_[0]),
        "terms": terms,
        "calibration": {
            "method": "sigmoid",
            "slope": float(calibrator.coef_[0, 0]),
            "intercept": float(calibrator.intercept_[0]),
        },
        "p3_artifact_sha256": freeze["artifact_sha256"],
    }
    model = LinearModel(spec)
    spec["background_mean_terms"] = {
        field: float(np.mean([model.terms(row)[field] for row in background]))
        for field in fitted.candidate.fields
    }
    return spec


def validate_export(frozen: dict, model: LinearModel, frame) -> dict:
    rows = records(frame, model.fields)
    raw, base = frozen["fitted"].score(frame)
    mapped = frozen["calibrator"].predict_proba(raw.reshape(-1, 1))[:, 1]
    exported_raw, exported_probability = model.score(rows)
    np.testing.assert_allclose(exported_raw, raw, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(exported_probability, mapped, rtol=1e-10, atol=1e-10)
    return {
        "rows": len(rows),
        "max_raw_error": float(np.max(np.abs(raw - exported_raw))),
        "max_probability_error": float(np.max(np.abs(mapped - exported_probability))),
    }


def write_export(directory: Path, specification: dict) -> None:
    write_json(directory / "model.json", specification)
