import asyncio
import csv
import ctypes
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def peak_memory_bytes() -> int:
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("page_faults", ctypes.c_ulong),
                ("peak", ctypes.c_size_t),
                ("working", ctypes.c_size_t),
                ("pool_peak_paged", ctypes.c_size_t),
                ("pool_paged", ctypes.c_size_t),
                ("pool_peak_nonpaged", ctypes.c_size_t),
                ("pool_nonpaged", ctypes.c_size_t),
                ("pagefile", ctypes.c_size_t),
                ("peak_pagefile", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        process_memory = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        process_memory.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        process_memory.restype = ctypes.c_int
        if not process_memory(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise OSError("Could not measure process memory.")
        return counters.peak
    import resource

    return int(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024)
    )


def main() -> None:
    start = perf_counter()
    from httpx import ASGITransport, AsyncClient

    from app.config import Settings
    from app.main import create_app
    from leadrank_model.ranking import ranking_order

    directory = ROOT / "artifacts/models/leadrank-v1"
    app = create_app(Settings(model_directory=directory))
    model = app.state.model
    source = list(
        csv.DictReader(
            (ROOT / "data/processed/validation.csv").open(encoding="ascii"), delimiter=";"
        )
    )
    source = [{field: row[field] for field in model.fields} for row in source]
    imported_seconds = perf_counter() - start

    def work(n: int) -> dict:
        begin = perf_counter()
        rows = [source[i % len(source)] for i in range(n)]
        text = StringIO()
        writer = csv.DictWriter(text, fieldnames=model.fields)
        writer.writeheader()
        writer.writerows(rows)
        encoded = text.getvalue()
        parsed = list(csv.DictReader(StringIO(encoded)))
        after_parse = perf_counter()
        scores, probabilities = model.score(parsed)
        order = ranking_order(scores, [f"LR{i:06}" for i in range(n)])
        json.dumps({"probability": probabilities, "order": order}, allow_nan=False)
        return {
            "rows": n,
            "csv_bytes": len(encoded.encode()),
            "parse_seconds": after_parse - begin,
            "total_seconds": perf_counter() - begin,
        }

    runs = [work(10000) for _ in range(3)]
    with ThreadPoolExecutor(max_workers=2) as workers:
        large = workers.submit(work, 50000)
        explanation = workers.submit(model.explain, source[0], version=model.version)
        large_result, explained = large.result(), explanation.result()

    async def check_api():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return (await client.get("/api/v1/health")).status_code

    report = {
        "import_and_load_seconds": imported_seconds,
        "warm_10k": runs,
        "concurrent_50k_and_explanation": large_result,
        "api_health": asyncio.run(check_api()),
        "explanation_units": explained["units"],
        "peak_process_bytes": peak_memory_bytes(),
        "scope": "local API loaded; CSV parse, model score, rank, JSON serialization; database writes follow in P6",
    }
    if (
        max(run["total_seconds"] for run in runs) > 60
        or report["peak_process_bytes"] > 512 * 1024**2
    ):
        raise RuntimeError(f"Resource target exceeded: {report}")
    (directory / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
