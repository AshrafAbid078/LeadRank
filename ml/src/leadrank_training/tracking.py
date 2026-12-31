import json
import os
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import psutil

from .source import sha256
from .splits import write_new


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def peak_rss_bytes() -> int:
    if os.name == "nt":
        return int(psutil.Process().memory_info().peak_wset)

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if platform.system() == "Darwin" else peak * 1024)


def fingerprint(root: Path, files: list[Path]) -> str:
    return sha256(
        "".join(
            f"{path.relative_to(root).as_posix()} {sha256(path.read_bytes())}\n"
            for path in sorted(files)
        ).encode("utf-8")
    )


def environment() -> dict:
    return {
        "python": platform.python_version(),
        "platform": platform.system(),
        "architecture": platform.machine(),
        "logical_cpu_count": os.cpu_count(),
        "packages": {
            name: version(name)
            for name in ("numpy", "pandas", "psutil", "scikit-learn", "scipy", "threadpoolctl")
        },
    }


def write_json(path: Path, data: dict) -> None:
    write_new(path, (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8"))
