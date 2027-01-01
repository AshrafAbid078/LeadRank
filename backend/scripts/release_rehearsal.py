"""Loopback-only synthetic load rehearsal. Never prints credentials or customer rows."""

import argparse
import csv
import ctypes
import io
import json
import os
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def memory(pid: int) -> dict[str, int]:
    if os.name == "nt":
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                *[
                    (name, ctypes.c_size_t)
                    for name in (
                        "peak",
                        "working",
                        "page_peak",
                        "page",
                        "nonpage_peak",
                        "nonpage",
                        "pagefile",
                        "pagefile_peak",
                    )
                ],
            ]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(Counters),
            wintypes.DWORD,
        ]
        handle = kernel.OpenProcess(0x410, False, pid)
        if not handle:
            raise RuntimeError("API process memory unavailable.")
        try:
            data = Counters()
            data.cb = ctypes.sizeof(data)
            if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(data), data.cb):
                raise RuntimeError("API memory unavailable.")
            return {"rss_bytes": data.working, "lifetime_peak_rss_bytes": data.peak}
        finally:
            kernel.CloseHandle(handle)
    status = Path(f"/proc/{pid}/status").read_text()
    values = {
        line.split(":")[0]: int(line.split()[1]) * 1024
        for line in status.splitlines()
        if line.startswith(("VmRSS:", "VmHWM:"))
    }
    return {"rss_bytes": values["VmRSS"], "lifetime_peak_rss_bytes": values["VmHWM"]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", default="http://127.0.0.1:3000")
    parser.add_argument("--api-pid", required=True, type=int)
    parser.add_argument("--output", type=Path, default=Path("../.local/runtime/p10-load.json"))
    args = parser.parse_args()
    parsed = urlsplit(args.origin)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use a loopback HTTP origin.")
    client = httpx.Client(base_url=args.origin + "/api/v1", timeout=180, follow_redirects=False)
    password = "Synthetic-only-" + uuid4().hex
    csrf = ""
    signed = False
    stage = "bootstrap"
    report = {
        "synthetic": True,
        "final_labels_accessed": False,
        "runs": [],
        "origin": args.origin,
        "schema": "0006_release",
    }
    stop = threading.Event()
    samples = []

    def poll():
        while not stop.wait(0.02):
            try:
                samples.append(memory(args.api_pid)["rss_bytes"])
            except OSError:
                pass

    thread = threading.Thread(target=poll, daemon=True)
    thread.start()

    def request(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        if response.status_code >= 400:
            raise RuntimeError("Rehearsal request failed.")
        return response

    def command(path, data=None, method="POST", revision=None, key=None):
        headers = {
            "Origin": args.origin,
            "X-CSRF-Token": csrf,
            "Idempotency-Key": key or str(uuid4()),
        }
        if revision is not None:
            headers["If-Match"] = str(revision)
        return request(method, path, json=data, headers=headers)

    try:
        report["readiness"] = request("GET", "/ready").json()
        csrf = request("GET", "/auth/session").json()["csrf_token"]
        command(
            "/auth/signup",
            {"email": "p10-load-" + uuid4().hex + "@example.com", "password": password},
        )
        signed = True
        csrf = request("GET", "/auth/session").json()["csrf_token"]
        sample = request("GET", "/samples/leads.csv")
        report["model_version"] = sample.headers["x-leadrank-model-version"]
        reader = csv.DictReader(io.StringIO(sample.text))
        fields = reader.fieldnames
        templates = list(reader)

        def payload(count):
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=fields)
            writer.writeheader()
            for index in range(count):
                writer.writerow(
                    {**templates[index % len(templates)], "customer_id": f"SYN_{index:06}"}
                )
            return buffer.getvalue().encode()

        def create():
            return command(
                "/campaigns",
                {
                    "name": "P10 isolated synthetic load",
                    "budget_minor": 1000000000,
                    "cost_per_call_minor": 2000,
                    "daily_capacity": 10000,
                    "start_date": datetime.now(UTC).date().isoformat(),
                    "duration_days": 7,
                    "value_per_subscription_minor": 15000,
                },
            ).json()

        previous = None
        for ordinal, count in enumerate([10000, 10000, 10000, 50000], 1):
            stage = f"run_{count}_{ordinal}"
            row = create()
            path = "/campaigns/" + row["id"]
            data = payload(count)
            begin = time.perf_counter()
            upload = request(
                "POST",
                path + "/imports",
                files={"file": ("synthetic.csv", data, "text/csv")},
                headers={
                    "Origin": args.origin,
                    "X-CSRF-Token": csrf,
                    "If-Match": str(row["revision"]),
                },
            ).json()
            upload_seconds = time.perf_counter() - begin
            row = command(
                path + "/imports/" + upload["import_preview"]["id"] + "/accept",
                {"counts": upload["import_preview"]["counts"]},
                revision=upload["revision"],
            ).json()
            score_key = str(uuid4())
            begin = time.perf_counter()
            with ThreadPoolExecutor(1) as executor:
                future = executor.submit(
                    command, path + "/score", {}, revision=row["revision"], key=score_key
                )
                if count == 50000 and previous:
                    detail = request("GET", previous).json()
                    explanation = detail["explanation"]
                    if not explanation["available"]:
                        raise RuntimeError("Overlapped explanation unavailable.")
                    if (
                        abs(
                            explanation["base_value"]
                            + sum(explanation["contributions"].values())
                            - detail["raw_score"]
                        )
                        > 1e-10
                    ):
                        raise RuntimeError("Overlapped explanation mismatch.")
                    report["explanation_overlap"] = True
                scored = future.result().json()
            score_seconds = time.perf_counter() - begin
            if ordinal == 1:
                replay = command(
                    path + "/score", {}, revision=row["revision"], key=score_key
                ).json()
                if replay != scored:
                    raise RuntimeError("Scoring replay changed the response.")
            first = request("GET", path + "/ranking?limit=1").json()["items"][0]
            previous = path + "/leads/" + first["lead_id"]
            begin = time.perf_counter()
            exported = request("GET", path + "/exports/ranking.csv")
            export_seconds = time.perf_counter() - begin
            records = csv.DictReader(io.StringIO(exported.text))
            seen = 0
            last_rank = 0
            for item in records:
                seen += 1
                if int(item["rank"]) != last_rank + 1:
                    raise RuntimeError("Export rank gap.")
                last_rank += 1
            if seen != count or upload["import_preview"]["counts"]["eligible"] != count:
                raise RuntimeError("Boundary count mismatch.")
            result = {
                "rows": count,
                "file_bytes": len(data),
                "upload_seconds": round(upload_seconds, 4),
                "score_seconds": round(score_seconds, 4),
                "export_seconds": round(export_seconds, 4),
                "export_rows": seen,
            }
            report["runs"].append(result)
            print(json.dumps(result), flush=True)
        stage = "inclusive_boundaries"
        boundary = create()
        path = "/campaigns/" + boundary["id"]
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow([*fields, "discarded"])
        writer.writerow([*[templates[0][f] for f in fields], ""])
        small = buffer.getvalue().encode()
        exact = small[:-2] + b"x" * (10_000_000 - len(small)) + small[-2:]
        if len(exact) != 10_000_000:
            raise RuntimeError("Boundary fixture size mismatch.")

        def preview(content):
            return client.post(
                path + "/imports",
                files={"file": ("synthetic.csv", content, "text/csv")},
                headers={
                    "Origin": args.origin,
                    "X-CSRF-Token": csrf,
                    "If-Match": str(boundary["revision"]),
                },
            )

        accepted = preview(exact)
        if accepted.status_code != 200:
            raise RuntimeError("Exact byte boundary rejected.")
        boundary["revision"] = accepted.json()["revision"]
        overflow = preview(exact + b"x")
        if overflow.status_code != 413:
            raise RuntimeError("Byte overflow accepted.")
        row_overflow = preview(payload(50001))
        if row_overflow.status_code != 413:
            raise RuntimeError("Row overflow accepted.")
        report["boundaries"] = {
            "accepted_bytes": 10_000_000,
            "byte_overflow_status": overflow.status_code,
            "accepted_rows": 50000,
            "row_overflow_status": row_overflow.status_code,
        }
        warm = [r["score_seconds"] for r in report["runs"] if r["rows"] == 10000]
        report["warm_10k_median_seconds"] = statistics.median(warm)
        report["warm_10k_worst_seconds"] = max(warm)
        report["target_10k_within_60s"] = max(warm) <= 60
        report["memory"] = {
            **memory(args.api_pid),
            "sampled_peak_rss_bytes": max(samples),
            "sample_interval_ms": 20,
        }
        report["target_api_under_512_mib"] = max(samples) < 512 * 1024 * 1024
        if not report["target_10k_within_60s"] or not report["target_api_under_512_mib"]:
            raise RuntimeError("Local release resource target missed.")
        report["status"] = "passed"
    finally:
        report["last_stage"] = stage
        report.setdefault("status", "failed")
        stop.set()
        thread.join(timeout=2)
        if signed:
            response = command(
                "/account", {"password": password, "confirmation": "DELETE"}, method="DELETE"
            )
            report["synthetic_account_deleted"] = response.status_code == 204
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        client.close()
    print("Synthetic local release load checks passed.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            "Release rehearsal failed: "
            + type(error).__name__
            + ". Inspect aggregate evidence; no customer payloads were printed.",
            flush=True,
        )
        raise SystemExit(1) from None
