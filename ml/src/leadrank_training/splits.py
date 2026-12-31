from pathlib import Path
from tempfile import NamedTemporaryFile

from .source import ORDINAL, sha256

DEVELOPMENT = ("training", "calibration", "validation")


def partition_ranges(total: int, ends: tuple[int, int, int]) -> dict[str, range]:
    if not 0 < ends[0] < ends[1] < ends[2] < 100:
        raise ValueError("Partition endpoints must increase between 0 and 100.")
    boundaries = [0, *(total * percent // 100 for percent in ends), total]
    if any(left == right for left, right in zip(boundaries, boundaries[1:], strict=False)):
        raise ValueError("Each partition must contain at least one record.")
    return {
        name: range(boundaries[index], boundaries[index + 1])
        for index, name in enumerate((*DEVELOPMENT, "final_test"))
    }


def write_partitions(
    header: bytes,
    records: list[bytes],
    ranges: dict[str, range],
    development_dir: Path,
    holdout_dir: Path,
) -> dict[str, dict]:
    payloads = {}
    manifest = {}
    for name, rows in ranges.items():
        path = (holdout_dir if name == "final_test" else development_dir) / f"{name}.csv"
        payload = (
            f"{ORDINAL};".encode("ascii")
            + header
            + b"".join(str(index + 1).encode("ascii") + b";" + records[index] for index in rows)
        )
        digest = sha256(payload)
        if path.exists() and sha256(path.read_bytes()) != digest:
            raise ValueError(f"{path.name} already exists with different content.")
        payloads[path] = payload
        manifest[name] = {
            "rows": len(rows),
            "first_ordinal": rows.start + 1,
            "last_ordinal": rows.stop,
            "sha256": digest,
        }

    for path, payload in payloads.items():
        write_new(path, payload)
    return manifest


def write_new(path: Path, payload: bytes) -> None:
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"{path.name} already exists with different content.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(payload)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
