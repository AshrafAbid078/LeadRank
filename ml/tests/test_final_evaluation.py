import importlib.util
from pathlib import Path

import pytest

from leadrank_training.source import COLUMNS, sha256

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/evaluate_final.py"
spec = importlib.util.spec_from_file_location("evaluate_final", SCRIPT)
evaluation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluation)


def test_final_access_marker_cannot_be_reused(tmp_path: Path) -> None:
    marker = tmp_path / "access.json"
    evaluation.acquire_access(marker, {"version": "synthetic"})
    with pytest.raises(FileExistsError):
        evaluation.acquire_access(marker, {"version": "synthetic"})


def test_final_reader_checks_digest_and_ordinals(tmp_path: Path) -> None:
    data = tmp_path / "synthetic.csv"
    row = ["1"] + ["0"] * (len(COLUMNS) - 1) + ["yes"]
    payload = (";".join(("row_ordinal", *COLUMNS)) + "\n" + ";".join(row) + "\n").encode()
    data.write_bytes(payload)
    partition = {"sha256": sha256(payload), "rows": 1, "first_ordinal": 1}
    assert evaluation.read_final(data, partition)["y"].tolist() == ["yes"]
    partition["first_ordinal"] = 2
    with pytest.raises(ValueError, match="ordinal"):
        evaluation.read_final(data, partition)
