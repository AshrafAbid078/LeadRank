import hashlib
import json
from pathlib import Path

from .pipeline import LinearModel


def load_model(path: Path, *, expected_sha256: str, expected_version: str) -> LinearModel:
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise ValueError("Model digest mismatch.")
    specification = json.loads(payload)
    if specification["version"] != expected_version:
        raise ValueError("Model version mismatch.")
    return LinearModel(specification)
