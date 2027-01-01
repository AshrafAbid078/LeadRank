"""Package and recover a local release in an isolated database schema.

No deployment, production migration, final-label access or Git commit occurs.
"""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import sysconfig
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import httpx
from psycopg import connect, sql
from pypdf import PdfReader

from app.config import Settings
from app.release import VERSION

ROOT = Path(__file__).resolve().parents[2]


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def build(output: Path) -> dict:
    output = output.resolve()
    if not output.is_relative_to(ROOT / ".local/release"):
        raise ValueError("Use the ignored local release directory.")
    output.mkdir(parents=True, exist_ok=True)
    paths = subprocess.check_output(
        ["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, text=True
    ).splitlines()
    files = {}
    with zipfile.ZipFile(output / "source.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(set(paths)):
            path = ROOT / name
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError("Source package cannot follow external links.")
            if path.is_file() and (not path.name.startswith(".env") or path.name == ".env.example"):
                content = path.read_bytes()
                files[name] = sha(content)
                archive.writestr(name, content)
    bundle = Settings().model_directory
    if bundle is None:
        raise ValueError("Configure the verified model bundle.")
    if not bundle.is_absolute():
        bundle = (Path.cwd() / bundle).resolve()
    manifest = json.loads((bundle / "manifest.json").read_bytes())
    extension = json.loads((bundle / "monitoring-manifest.json").read_bytes())
    model_files = {
        **manifest["files"],
        **extension["files"],
        "model.json": manifest["model_sha256"],
    }
    for name, digest in model_files.items():
        if Path(name).name != name or name.startswith("."):
            raise ValueError("Unsafe model package member.")
        if sha((bundle / name).read_bytes()) != digest:
            raise ValueError("Model bundle digest mismatch.")
    model_files.update(
        {
            name: sha((bundle / name).read_bytes())
            for name in ["manifest.json", "monitoring-manifest.json"]
        }
    )
    with zipfile.ZipFile(output / "model.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name in model_files:
            archive.write(bundle / name, name)
    receipt = {
        "release": VERSION,
        "schema": "0006_release",
        "model_version": manifest["version"],
        "model_sha256": manifest["model_sha256"],
        "base_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "uncommitted_worktree": bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
        ),
        "source_files": files,
        "model_files": model_files,
        "source_zip_sha256": sha((output / "source.zip").read_bytes()),
        "model_zip_sha256": sha((output / "model.zip").read_bytes()),
        "final_labels_accessed": False,
        "deployed": False,
    }
    (output / "manifest.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def unpack(archive: Path, target: Path, digests: dict) -> None:
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zipped:
        if set(zipped.namelist()) != set(digests):
            raise ValueError("Unexpected archive members.")
        for name, digest in digests.items():
            path = (target / name).resolve()
            if not path.is_relative_to(target.resolve()):
                raise ValueError("Unsafe archive path.")
            content = zipped.read(name)
            if sha(content) != digest:
                raise ValueError("Archive member digest mismatch.")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


def probe(output: Path, receipt: dict) -> dict:
    restored = output / ("restored-" + uuid4().hex[:12])
    if (
        sha((output / "source.zip").read_bytes()) != receipt["source_zip_sha256"]
        or sha((output / "model.zip").read_bytes()) != receipt["model_zip_sha256"]
    ):
        raise ValueError("Archive digest mismatch.")
    unpack(output / "source.zip", restored / "source", receipt["source_files"])
    unpack(output / "model.zip", restored / "model", receipt["model_files"])
    base_url = Settings().database_url
    if base_url is None:
        raise ValueError("Configure local PostgreSQL.")
    parsed = urlsplit(base_url.get_secret_value())
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Recovery rehearsal requires local PostgreSQL.")
    namespace = "rehearsal_" + uuid4().hex
    with connect(base_url.get_secret_value()) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(namespace)))
    query = dict(parse_qsl(parsed.query))
    query["options"] = "-csearch_path=" + namespace + " -cTimeZone=UTC"
    isolated = urlunsplit(parsed._replace(query=urlencode(query, quote_via=quote)))
    env = {
        **os.environ,
        "DATABASE_URL": isolated,
        "MODEL_DIRECTORY": str(restored / "model"),
        "APP_ORIGIN": "http://127.0.0.1:3000",
        "COOKIE_SECURE": "false",
        "RESET_DELIVERY": "disabled",
        "PYTHONPATH": os.pathsep.join(
            [
                str(restored / "source/backend"),
                str(restored / "source/shared/src"),
                sysconfig.get_paths()["purelib"],
            ]
        ),
    }
    executable = getattr(sys, "_base_executable", sys.executable)
    cwd = restored / "source/backend"
    child = None
    result = {
        "release": VERSION,
        "isolated_schema": True,
        "final_labels_accessed": False,
        "deployed": False,
    }
    try:
        migrated = subprocess.run(
            [executable, "-m", "alembic", "upgrade", "head"],
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=30,
        )
        if migrated.returncode:
            raise RuntimeError("Restored migrations failed.")
        start = time.perf_counter()
        child = subprocess.Popen(
            [executable, "-m", "scripts.serve_api", "--port", "8101"],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        with httpx.Client(base_url="http://127.0.0.1:8101/api/v1", timeout=3) as client:
            ready = None
            for _ in range(100):
                try:
                    response = client.get("/ready")
                    if response.status_code == 200:
                        ready = response.json()
                        break
                except httpx.HTTPError:
                    pass
                if child.poll() is not None:
                    raise RuntimeError("Restored server did not start.")
                time.sleep(0.1)
            if ready is None:
                raise RuntimeError("Restored readiness unavailable.")
            result["cold_ready_seconds"] = round(time.perf_counter() - start, 4)
            result["readiness"] = ready
            csrf = client.get("/auth/session").json()["csrf_token"]
            headers = {"Origin": "http://127.0.0.1:3000", "X-CSRF-Token": csrf}
            response = client.post(
                "/auth/signup",
                json={
                    "email": "restore-" + uuid4().hex + "@example.com",
                    "password": "Synthetic-only-" + uuid4().hex,
                },
                headers=headers,
            )
            if response.status_code != 201:
                raise RuntimeError("Restored signup failed.")
            headers["X-CSRF-Token"] = client.get("/auth/session").json()["csrf_token"]
            headers["Idempotency-Key"] = str(uuid4())
            created = client.post(
                "/campaigns",
                json={
                    "name": "Restored synthetic campaign",
                    "budget_minor": 10000,
                    "cost_per_call_minor": 2000,
                    "daily_capacity": 2,
                    "start_date": "2030-01-01",
                    "duration_days": 7,
                    "value_per_subscription_minor": 15000,
                },
                headers=headers,
            )
            if created.status_code != 201:
                raise RuntimeError("Restored campaign creation failed.")
            row = created.json()
            base = "/campaigns/" + row["id"]
            data = client.get("/samples/leads.csv").content
            headers["If-Match"] = str(row["revision"])
            imported = client.post(
                base + "/imports",
                files={"file": ("synthetic.csv", data, "text/csv")},
                headers=headers,
            )
            if imported.status_code != 200:
                raise RuntimeError("Restored import failed.")
            row = imported.json()
            headers["If-Match"] = str(row["revision"])
            headers["Idempotency-Key"] = str(uuid4())
            accepted = client.post(
                base + "/imports/" + row["import_preview"]["id"] + "/accept",
                json={"counts": row["import_preview"]["counts"]},
                headers=headers,
            )
            if accepted.status_code != 200:
                raise RuntimeError("Restored acceptance failed.")
            row = accepted.json()
            headers["If-Match"] = str(row["revision"])
            headers["Idempotency-Key"] = str(uuid4())
            scored = client.post(base + "/score", json={}, headers=headers)
            if scored.status_code != 200:
                raise RuntimeError("Restored score failed.")
            lead = client.get(base + "/ranking").json()["items"][0]
            explained = client.get(base + "/leads/" + lead["lead_id"]).json()
            if not explained["explanation"]["available"]:
                raise RuntimeError("Restored explanation failed.")
            monitored = client.get(base + "/monitoring").json()
            if not monitored["monitoring"]["available"]:
                raise RuntimeError("Restored monitoring reference unavailable.")
            headers["Idempotency-Key"] = str(uuid4())
            pinned = client.post(base + "/reports", json={}, headers=headers)
            if pinned.status_code != 201:
                raise RuntimeError("Restored report failed.")
            pdf = client.get(base + "/exports/report.pdf?report_id=" + pinned.json()["report_id"])
            if pdf.status_code != 200 or not PdfReader(io.BytesIO(pdf.content), strict=True).pages:
                raise RuntimeError("Restored PDF failed.")
            headers["Idempotency-Key"] = str(uuid4())
            scenario = client.post(
                base + "/scenarios",
                json={
                    "name": "Retained aggregate",
                    "model_version": scored.json()["model_version"],
                    "ranking_revision": scored.json()["revision"],
                    "inputs": {
                        key: row[key]
                        for key in [
                            "budget_minor",
                            "cost_per_call_minor",
                            "daily_capacity",
                            "duration_days",
                            "value_per_subscription_minor",
                        ]
                    },
                },
                headers=headers,
            )
            if scenario.status_code != 201:
                raise RuntimeError("Restored scenario failed.")
            # Restart the exact extracted candidate while retaining its database state.
            child.terminate()
            child.wait(timeout=10)
            try:
                client.get("/health")
                raise RuntimeError("Stopped API remained reachable.")
            except httpx.HTTPError:
                pass
            restart = time.perf_counter()
            child = subprocess.Popen(
                [executable, "-m", "scripts.serve_api", "--port", "8101"],
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            recovered = False
            for _ in range(100):
                try:
                    if client.get("/ready").status_code == 200:
                        recovered = True
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.1)
            if not recovered:
                raise RuntimeError("Restart did not recover readiness.")
            result["restart_ready_seconds"] = round(time.perf_counter() - restart, 4)
            if client.get(base + "/ranking").json()["items"][0] != lead:
                raise RuntimeError("Restart changed ranking.")
            if client.get(base + "/reports/" + pinned.json()["report_id"]).json() != pinned.json():
                raise RuntimeError("Restart changed report.")
            if client.get("/scenarios/" + scenario.json()["id"]).json() != scenario.json():
                raise RuntimeError("Restart changed scenario.")
            result["restart_recovery"] = True
            with connect(isolated) as db:
                db.execute(
                    "UPDATE campaigns SET state='Completed',completed_at=now()-interval '90 days 1 second' WHERE id=%s",
                    (row["id"],),
                )
            if client.get(base + "/ranking").status_code != 410:
                raise RuntimeError("Restored retention guard failed.")
            if client.get("/scenarios/" + scenario.json()["id"]).status_code != 200:
                raise RuntimeError("Restored aggregate recovery failed.")
            result.update(
                {
                    "status": "passed",
                    "sample_rows": 20,
                    "scoring": True,
                    "explanation": True,
                    "retention_denial": True,
                    "saved_scenario_retained": True,
                }
            )
    finally:
        if child is not None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
        with connect(base_url.get_secret_value()) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace)))
    (output / "recovery.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / ".local/release/rc1")
    args = parser.parse_args()
    receipt = build(args.output)
    result = probe(args.output.resolve(), receipt)
    print(
        json.dumps(
            {
                "release": VERSION,
                "source_zip_sha256": receipt["source_zip_sha256"],
                "recovery": result,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            "Local release packaging/recovery failed: "
            + type(error).__name__
            + ". No credentials or customer payloads printed.",
            flush=True,
        )
        raise SystemExit(1) from None
