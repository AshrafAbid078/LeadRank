from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest
from alembic import command as migration
from alembic.config import Config
from calling_helpers import active, advance, current, generate, listed, outcome, transition
from campaign_helpers import command, create
from conftest import Browser
from psycopg import connect
from sqlalchemy.exc import DBAPIError

from app.domain.retention import completion
from app.services import accounts, retention


def closed(browser, auth_app, count=20):
    row = active(browser, auth_app, count=count, budget_minor=100000)
    assert generate(browser, row).status_code == 201
    items = listed(browser, row)["items"]
    assert outcome(browser, row, items[0], "subscribed").status_code == 200
    response = transition(browser, current(browser, row), "Completed")
    assert response.status_code == 200
    return response.json(), items


def test_exact_boundary_denies_every_surface_while_cleanup_is_locked(campaign_browser, auth_app):
    browser = campaign_browser
    row, items = closed(browser, auth_app)
    path = "/campaigns/" + row["id"]
    lead = items[0]["lead_id"]
    saved = command(
        browser,
        path + "/scenarios",
        {
            "name": "Permitted aggregate",
            "inputs": {
                "budget_minor": 10000,
                "cost_per_call_minor": 2000,
                "daily_capacity": 2,
                "duration_days": 2,
                "value_per_subscription_minor": 15000,
            },
            "model_version": row["model_version"],
            "ranking_revision": row["revision"],
        },
    )
    assert saved.status_code == 201
    report_key = str(uuid4())
    report = command(browser, path + "/reports", {}, key=report_key).json()
    start = datetime.fromisoformat(row["completed_at"])
    with connect(auth_app[1]) as db:
        # Preserve a committed payload to exercise denial before receipt replay.
        db.execute("UPDATE command_receipts SET expires_at=%s", (start + timedelta(days=91),))
    with connect(auth_app[1]) as blocker:
        blocker.execute("SELECT pg_advisory_xact_lock(9010180)")
        advance(browser, auth_app, timestamp=start + timedelta(days=90) - timedelta(microseconds=1))
        assert browser.request("GET", path + "/ranking").status_code == 200
        auth_app[2][0] += timedelta(microseconds=1)
        for suffix in [
            "",
            "/ranking",
            "/leads/" + lead,
            "/leads/" + lead + "/explanation",
            "/daily-lists/2030-01-10",
            "/attempts/" + items[0]["id"] + "/history",
            "/ledger",
            "/monitoring",
            "/estimates",
            "/reports",
            "/reports/" + report["report_id"],
            "/exports/ranking.csv",
            "/exports/daily.csv?date=2030-01-10",
            "/exports/report.pdf?report_id=" + report["report_id"],
        ]:
            response = browser.request("GET", path + suffix)
            assert response.status_code == 410, (suffix, response.status_code)
            assert response.json()["code"] == "campaign_data_expired"
        assert command(browser, path + "/daily-lists", {}).status_code == 410
        assert command(browser, path + "/reports", {}, key=report_key).status_code == 410
        other = Browser(auth_app[0])
        other.bootstrap()
        assert (
            other.mutate(
                "/auth/signup",
                {
                    "email": "retention-other@example.com",
                    "password": "other synthetic test password",
                },
            ).status_code
            == 201
        )
        other.bootstrap()
        assert other.request("GET", path + "/ranking").status_code == 404
        assert (
            command(
                browser, path + "/simulate", {"scenarios": [saved.json()["inputs"]]}
            ).status_code
            == 410
        )
        assert browser.request("GET", "/campaigns").json()["items"] == []
        assert browser.request("GET", "/dashboard").json()["campaigns"] == 0
        assert (
            browser.request("GET", "/scenarios/" + saved.json()["id"]).json()["results"]
            == saved.json()["results"]
        )
        with connect(auth_app[1]) as db:
            assert (
                db.execute(
                    "SELECT count(*) FROM leads WHERE campaign_id=%s", (row["id"],)
                ).fetchone()[0]
                == 20
            )
    # Progresses during ordinary API reads; physical work is independently bounded.
    for _ in range(25):
        assert browser.request("GET", "/campaigns").status_code == 200
    with connect(auth_app[1]) as db:
        for table in [
            "leads",
            "predictions",
            "attempts",
            "lead_call_state",
            "daily_lists",
            "budget_entries",
            "outcome_revisions",
            "report_snapshots",
            "monitoring_snapshots",
            "imports",
            "outcome_import_rows",
        ]:
            assert (
                db.execute(
                    "SELECT count(*) FROM " + table + " WHERE campaign_id=%s", (row["id"],)
                ).fetchone()[0]
                == 0
            )
        metadata = db.execute(
            "SELECT name,data_purged_at,reserved_minor FROM campaigns WHERE id=%s", (row["id"],)
        ).fetchone()
        assert metadata[0] == "Expired campaign" and metadata[1] is not None
        assert metadata[2] == 4000  # Historical aggregate is not a fabricated refund.
        assert (
            db.execute(
                "SELECT count(*) FROM audit_logs WHERE object_id=%s", (row["id"],)
            ).fetchone()[0]
            == 0
        )
    assert browser.request("GET", "/scenarios/" + saved.json()["id"]).status_code == 200
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    with pytest.raises(DBAPIError, match="Retention has run"):
        migration.downgrade(config, "0005_analytics")


def test_bounded_cleanup_and_a_draft_are_preserved(campaign_browser, auth_app):
    browser = campaign_browser
    row, _ = closed(browser, auth_app, count=1005)
    draft = create(browser, name="Unfinished configuration")
    expiry = datetime.fromisoformat(row["completed_at"]) + timedelta(days=90)
    with connect(auth_app[1]) as db:
        before = db.execute(
            "SELECT count(*) FROM leads WHERE campaign_id=%s", (row["id"],)
        ).fetchone()[0]
    # Complete early phases, observing that no request deletes over 500 lead rows.
    for _ in range(30):
        retention.maintain(auth_app[0].state.settings, expiry)
        with connect(auth_app[1]) as db:
            remaining = db.execute(
                "SELECT count(*) FROM leads WHERE campaign_id=%s", (row["id"],)
            ).fetchone()[0]
        assert 0 <= before - remaining <= 500
        before = remaining
    assert before == 0
    with connect(auth_app[1]) as db:
        assert (
            db.execute("SELECT name FROM campaigns WHERE id=%s", (draft["id"],)).fetchone()[0]
            == "Unfinished configuration"
        )


def test_unobserved_paused_expiry_uses_original_local_end(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, duration_days=1)
    row = transition(browser, current(browser, row), "Paused").json()
    end = datetime(2030, 1, 10, 18, tzinfo=UTC)  # 11 January 00:00 in Dhaka.
    with connect(auth_app[1]) as db:
        db.execute("SET LOCAL TIME ZONE 'America/New_York'")
        for difference, expected in [(timedelta(microseconds=-1), False), (timedelta(), True)]:
            due = db.execute(
                "SELECT (" + retention.DUE + ") FROM campaigns WHERE id=%s",
                (end + timedelta(days=90) + difference, row["id"]),
            ).fetchone()[0]
            assert due is expected
    assert completion({**row, "start_date": datetime(2030, 1, 10).date()}) == end
    with connect(auth_app[1]) as blocker:
        blocker.execute("SELECT pg_advisory_xact_lock(9010180)")
        advance(browser, auth_app, timestamp=end + timedelta(days=90))
        response = browser.request("GET", "/campaigns/" + row["id"])
        assert response.status_code == 410
    assert browser.request("GET", "/campaigns").json()["items"] == []


def test_audit_request_correlation_and_unhandled_error_redaction(
    campaign_browser, auth_app, monkeypatch, caplog
):
    browser = campaign_browser
    row = create(browser)
    response = command(browser, "/campaigns/" + row["id"] + "/duplicate", {})
    assert response.status_code == 201
    with connect(auth_app[1]) as db:
        ids = [
            row[0]
            for row in db.execute(
                "SELECT request_id FROM audit_logs WHERE request_id IS NOT NULL"
            ).fetchall()
        ]
    assert response.headers["x-request-id"] in ids

    def fail(*args, **kwargs):
        raise RuntimeError("RAW_PRIVATE_CUSTOMER_AND_SECRET")

    monkeypatch.setattr(accounts, "delete_account", fail)
    response = browser.mutate(
        "/account", {"password": "long private test password", "confirmation": "DELETE"}, "DELETE"
    )
    assert response.status_code == 500
    assert "RAW_PRIVATE" not in response.text and "RAW_PRIVATE" not in caplog.text
    assert "request_id=" in caplog.text


def test_schema_and_required_model_readiness(campaign_browser, auth_app):
    browser = campaign_browser
    assert browser.request("GET", "/ready").status_code == 200
    auth_app[0].state.settings.require_model = True
    auth_app[0].state.model = None
    response = browser.request("GET", "/ready")
    assert response.status_code == 503 and response.json()["model"] == "unavailable"
    with connect(auth_app[1]) as db:
        db.execute("UPDATE alembic_version SET version_num='incompatible'")
    response = browser.request("GET", "/ready")
    assert response.status_code == 503 and response.json()["schema"] == "incompatible"


def test_account_deletion_does_not_deadlock_ancillary_cleanup(
    campaign_browser, auth_app, monkeypatch
):
    row, _ = closed(campaign_browser, auth_app)
    expiry = datetime.fromisoformat(row["completed_at"]) + timedelta(days=90)
    old_event = uuid4()
    reached = Event()
    original = retention.purge_one

    def coordinated(db, timestamp):
        reached.set()
        return original(db, timestamp)

    monkeypatch.setattr(retention, "purge_one", coordinated)
    with connect(auth_app[1]) as db:
        owner = db.execute("SELECT owner_id FROM campaigns WHERE id=%s", (row["id"],)).fetchone()[0]
        db.execute(
            "INSERT INTO audit_logs(id,actor_id,action,created_at) VALUES (%s,%s,'synthetic_old',%s)",
            (old_event, owner, expiry - timedelta(days=181)),
        )
    with ThreadPoolExecutor(1) as executor:
        with connect(auth_app[1]) as deletion:
            deletion.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (owner,))
            future = executor.submit(retention.maintain, auth_app[0].state.settings, expiry)
            assert reached.wait(10)
            # Audit cleanup committed before trying to take the owner's lock.
            assert (
                deletion.execute(
                    "SELECT count(*) FROM audit_logs WHERE id=%s", (old_event,)
                ).fetchone()[0]
                == 0
            )
            deletion.execute(
                "UPDATE audit_logs SET actor_id=NULL,object_id=NULL WHERE actor_id=%s", (owner,)
            )
            deletion.execute("DELETE FROM users WHERE id=%s", (owner,))
        future.result(timeout=10)
    with connect(auth_app[1]) as db:
        assert (
            db.execute("SELECT count(*) FROM campaigns WHERE id=%s", (row["id"],)).fetchone()[0]
            == 0
        )
