import hashlib
import json
from pathlib import Path

import pytest

from app.config import Settings
from app.main import create_app


def test_configured_model_loads_once_and_tampered_model_fails_startup(tmp_path: Path) -> None:
    payload = json.dumps(
        {
            "format": "leadrank-linear-v1",
            "version": "synthetic",
            "fields": ["previous"],
            "terms": {
                "previous": {"kind": "numeric", "impute": 0, "mean": 0, "scale": 1, "weight": 1}
            },
            "intercept": 0,
            "calibration": {"slope": 1, "intercept": 0},
            "background_mean_terms": {"previous": 0},
        }
    ).encode()
    (tmp_path / "model.json").write_bytes(payload)
    (tmp_path / "manifest.json").write_text(
        json.dumps({"version": "synthetic", "model_sha256": hashlib.sha256(payload).hexdigest()})
    )
    settings = Settings(_env_file=None, model_directory=tmp_path)
    api = create_app(settings)
    assert api.state.model.score([{"previous": 2}])[0] == [2]
    assert api.state.model.explain({"previous": 2}, version="synthetic")["raw_score"] == 2
    (tmp_path / "model.json").write_bytes(payload + b" ")
    with pytest.raises(ValueError, match="digest"):
        create_app(settings)
