import argparse
import json
import sys
import tomllib
from pathlib import Path

ML_DIR = Path(__file__).resolve().parents[1]
REPO = ML_DIR.parent
sys.path.insert(0, str(ML_DIR / "src"))

from leadrank_training.quality import audit, read_frozen_development  # noqa: E402
from leadrank_training.source import read_source, sha256  # noqa: E402
from leadrank_training.splits import partition_ranges, write_new, write_partitions  # noqa: E402


def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("utf-8")


def prepare(archive: Path, holdout_dir: Path, development_dir: Path) -> None:
    if archive.resolve().is_relative_to(REPO) or holdout_dir.resolve().is_relative_to(REPO):
        raise ValueError("Store the source archive and the final holdout outside the workspace.")
    development_dir = development_dir.resolve()
    holdout_dir = holdout_dir.resolve()
    if development_dir.is_relative_to(holdout_dir) or holdout_dir.is_relative_to(development_dir):
        raise ValueError("Use independent directories for development and final evaluation.")

    config = tomllib.loads((ML_DIR / "configs/dataset.toml").read_text(encoding="utf-8"))
    source = config["source"]
    data, header, records = read_source(archive, source)
    split = config["split"]
    ends = tuple(split[f"{name}_end_percent"] for name in ("training", "calibration", "validation"))
    ranges = partition_ranges(len(records), ends)
    partitions = write_partitions(header, records, ranges, development_dir, holdout_dir)
    manifest = {
        "schema_version": 1,
        "source": {
            **source,
            "member_bytes": len(data),
            "member_sha256": sha256(data),
            "parser": "Python csv, strict ASCII, semicolon",
        },
        "split": split,
        "partitions": partitions,
    }
    write_new(development_dir / "split-manifest.json", json_bytes(manifest))
    print(f"Prepared {len(records):,} ordered rows. Final test separated before the audit.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare and audit the D01 dataset.")
    parser.add_argument("--development-dir", type=Path, default=REPO / "data/processed")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("prepare")
    ingest.add_argument("--archive", type=Path, required=True)
    ingest.add_argument("--holdout-dir", type=Path, required=True)
    profile = commands.add_parser("audit")
    profile.add_argument("--output", type=Path, default=REPO / "artifacts/reports/p1-quality.json")
    args = parser.parse_args()

    if args.command == "prepare":
        prepare(args.archive, args.holdout_dir, args.development_dir)
    else:
        results = audit(
            read_frozen_development(args.development_dir, ML_DIR / "configs/split-manifest.json")
        )
        write_new(args.output, json_bytes(results))
        print(f"Audited {results['development']['rows']:,} development rows.")


if __name__ == "__main__":
    main()
