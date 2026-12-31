import hashlib
import json
from pathlib import Path

import pytest

from leadrank_model.bundle import load_model


def test_bundle_digest_and_version_are_checked(tmp_path: Path) -> None:
    path = tmp_path / "model.json"
    payload = json.dumps(
        {
            "format": "leadrank-linear-v1",
            "version": "synthetic",
            "fields": ["previous"],
            "terms": {
                "previous": {"kind": "numeric", "impute": 0, "mean": 0, "scale": 1, "weight": 2}
            },
            "intercept": -1,
            "calibration": {"slope": 1, "intercept": 0},
            "background_mean_terms": {"previous": 0},
        }
    ).encode()
    path.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    model = load_model(path, expected_sha256=digest, expected_version="synthetic")
    assert model.score([{"previous": 2}])[0] == [3]
    with pytest.raises(ValueError, match="digest"):
        load_model(path, expected_sha256="0" * 64, expected_version="synthetic")
    with pytest.raises(ValueError, match="version"):
        load_model(path, expected_sha256=digest, expected_version="wrong")
