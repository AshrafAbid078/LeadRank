import json
from pathlib import Path

from leadrank_model.bundle import load_model
from leadrank_model.pipeline import LinearModel


def load_runtime(directory: Path) -> LinearModel:
    manifest = json.loads((directory / "manifest.json").read_bytes())
    return load_model(
        directory / "model.json",
        expected_sha256=manifest["model_sha256"],
        expected_version=manifest["version"],
    )
