import csv
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from leadrank_training.leakage import EXCLUDED, SET_A, SET_B, check_feature_sets
from leadrank_training.quality import audit, read_development
from leadrank_training.source import COLUMNS, read_source, sha256
from leadrank_training.splits import partition_ranges, write_partitions


def example_archive(directory: Path, header: tuple[str, ...] = COLUMNS) -> tuple[Path, dict]:
    data = StringIO()
    writer = csv.writer(data, delimiter=";")
    writer.writerow(header)
    for index in range(100):
        writer.writerow(
            [
                35,
                "services",
                "single",
                "high.school",
                "unknown",
                "no",
                "no",
                "cellular",
                "nov" if index >= 60 else "may",
                "mon",
                40,
                1,
                999 if index % 2 else 0,
                1,
                "success",
                1.0,
                94.0,
                -40.0,
                4.0,
                5100,
                "yes" if index % 2 else "no",
            ],
        )
    inner = BytesIO()
    with ZipFile(inner, "w") as archive:
        archive.writestr("full.csv", data.getvalue())
    path = directory / "uci.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("additional.zip", inner.getvalue())
    return path, {
        "archive_sha256": sha256(path.read_bytes()),
        "inner_archive": "additional.zip",
        "member": "full.csv",
        "encoding": "ascii",
        "rows": 100,
    }


def test_manifest_preserves_exact_uci_cutoffs() -> None:
    ranges = partition_ranges(41_188, (60, 70, 85))
    assert [(name, block.start + 1, block.stop) for name, block in ranges.items()] == [
        ("training", 1, 24_712),
        ("calibration", 24_713, 28_831),
        ("validation", 28_832, 35_009),
        ("final_test", 35_010, 41_188),
    ]


def test_development_audit_does_not_open_holdout(tmp_path: Path) -> None:
    path, source = example_archive(tmp_path)
    _, header, records = read_source(path, source)
    dev_dir = tmp_path / "development"
    holdout_dir = tmp_path / "holdout"
    manifest = {
        "partitions": write_partitions(
            header, records, partition_ranges(len(records), (60, 70, 85)), dev_dir, holdout_dir
        ),
    }
    assert [file.name for file in holdout_dir.iterdir()] == ["final_test.csv"]
    moved = tmp_path / "isolated"
    holdout_dir.rename(moved)

    result = audit(read_development(dev_dir, manifest))
    assert set(result["partitions"]) == {"training", "calibration", "validation"}
    assert result["development"]["rows"] == 85
    assert result["development"]["last"] == 85
    assert result["columns"]["pdays"]["sentinel_999"] == 42
    assert result["columns"]["pdays"]["quantiles"]["min"] == 0
    assert result["columns"]["default"]["unknown"] == 85
    assert result["columns"]["month"]["unseen_in_training"] == 25
    assert result["history_flags"]["previous_gt_zero_with_999"] == 42
    assert result["duplicates"]["a_inputs"]["excess_rows"] == 83
    assert result["folds"][0]["evaluation"]["first"] == result["folds"][0]["fit"]["last"] + 1

    with (dev_dir / "training.csv").open("ab") as stream:
        stream.write(b"extra\n")
    with pytest.raises(ValueError, match="does not match the split manifest"):
        read_development(dev_dir, manifest)


def test_source_rejects_variant_or_changed_bytes(tmp_path: Path) -> None:
    path, metadata = example_archive(tmp_path, ("not_age", *COLUMNS[1:]))
    with pytest.raises(ValueError, match="header"):
        read_source(path, metadata)
    metadata["archive_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="SHA-256"):
        read_source(path, metadata)


def test_feature_allowlists_block_outcomes_and_after_call_columns() -> None:
    check_feature_sets()
    assert len(SET_A) == 10 and len(SET_B) == 18
    assert set(SET_A) < set(SET_B)
    assert {"duration", "campaign", "y", "row_ordinal"} <= EXCLUDED
    assert not set(SET_B).intersection(EXCLUDED)
