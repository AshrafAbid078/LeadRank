"""Read only whitelisted, digest-verified aggregate artifacts for the loaded version."""

import hashlib
import json
from math import isfinite
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from leadrank_model.pipeline import LinearModel

DOCUMENTS = {
    "model_card": ("MODEL_CARD.md", False),
    "data_quality": ("data_quality.md", True),
    "experiments": ("experiments.md", True),
    "model_improvement": ("model_improvement.md", True),
    "evaluation": ("MODEL_EVALUATION.md", False),
}


def artifact(
    directory: Path | None,
    model: LinearModel | None,
    version: str,
    name: str,
    *,
    extension: bool = False,
) -> bytes:
    if directory is None or model is None or model.version != version:
        raise ValueError("The matching artifact bundle is unavailable.")
    manifest = json.loads(
        (directory / ("monitoring-manifest.json" if extension else "manifest.json")).read_bytes()
    )
    original = json.loads((directory / "manifest.json").read_bytes())
    model_bytes = (directory / "model.json").read_bytes()
    digest = hashlib.sha256(model_bytes).hexdigest()
    if (
        manifest["version"] != version
        or manifest["model_sha256"] != digest
        or original["model_sha256"] != digest
        or json.loads(model_bytes) != model.specification
    ):
        raise ValueError("Artifact model/version mismatch.")
    payload = (directory / name).read_bytes()
    if len(payload) > 2_000_000 or hashlib.sha256(payload).hexdigest() != manifest["files"].get(
        name
    ):
        raise ValueError("Artifact digest verification failed.")
    return payload


def reference(directory: Path | None, model: LinearModel | None, version: str) -> dict[str, Any]:
    data = artifact(directory, model, version, "monitoring-reference-v1.json", extension=True)
    parsed = json.loads(data)
    if parsed["format"] != "leadrank-monitoring-v1" or parsed["version"] != version:
        raise ValueError("Unsupported reference.")
    if model is None or set(parsed["features"]) != set(model.fields):
        raise ValueError("Reference fields differ from the loaded model.")
    for size in (parsed["training_rows"], parsed["validation_rows"]):
        if type(size) is not int or size <= 0:
            raise ValueError("Invalid reference population.")
    for item in [*parsed["features"].values(), parsed["prediction"]]:
        counts = item["counts"]
        edges = item.get("edges")
        if (
            not isinstance(counts, dict)
            or not 1 <= len(counts) <= 128
            or any(type(v) is not int or v < 0 for v in counts.values())
        ):
            raise ValueError("Invalid reference counts.")
        if edges is not None and (
            not isinstance(edges, list)
            or len(edges) > 64
            or any(type(v) not in (int, float) or not isfinite(v) for v in edges)
            or edges != sorted(set(edges))
        ):
            raise ValueError("Invalid reference edges.")
    return {"digest": hashlib.sha256(data).hexdigest(), "data": parsed}


def document(
    directory: Path | None, model: LinearModel | None, version: str, kind: str
) -> dict[str, Any]:
    if kind not in DOCUMENTS:
        raise HTTPException(404, "Document is unavailable.")
    name, extension = DOCUMENTS[kind]
    try:
        payload = artifact(directory, model, version, name, extension=extension)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            503, "The verified document for this model version is unavailable."
        ) from exc
    return {
        "model_version": version,
        "document": kind,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "content": payload.decode("utf-8"),
    }


def overview(directory: Path | None, model: LinearModel | None) -> dict[str, Any]:
    if model is None:
        raise HTTPException(503, "The model is unavailable.")
    result: dict[str, Any] = {
        "model_version": model.version,
        "fields": list(model.fields),
        "documents": list(DOCUMENTS),
        "limitations": [
            "Historical propensity is not causal lift.",
            "No validated accuracy claim for Bangladesh.",
            "Probabilities can underpredict; inspect the published calibration results.",
        ],
    }
    for key, name in [("global_shap", "global-shap.json"), ("evaluation", "evaluation.json")]:
        try:
            data = json.loads(artifact(directory, model, model.version, name))
            if not isinstance(data, dict):
                raise ValueError("Aggregate must be a structured object.")
            if data.get("version", model.version) != model.version:
                raise ValueError("Aggregate version mismatch.")
            if key == "global_shap" and (
                data["units"] != "raw_log_odds"
                or set(data["mean_absolute_shap"]) != set(model.fields)
                or any(
                    type(value) not in (int, float) or not isfinite(value) or value < 0
                    for value in data["mean_absolute_shap"].values()
                )
            ):
                raise ValueError("Unsupported explanation summary scale or fields.")
            result[key] = {
                "available": True,
                "data": data,
            }
        except (OSError, ValueError, KeyError, TypeError):
            result[key] = {
                "available": False,
                "reason": "Verified same-version aggregate artifact is unavailable.",
            }
    return result
