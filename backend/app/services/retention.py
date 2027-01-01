"""Deny expired reads immediately; clean one bounded phase during API use."""

from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException
from psycopg import Connection

from app.api.dependencies import connection
from app.config import Settings
from app.domain.retention import completion, expired, expires_at

Row = dict[str, Any]
BATCH = 500
DUE = """data_purged_at IS NULL AND coalesce(retention_expires_at,
        CASE WHEN state IN ('Active','Paused') OR completion_reason='end_date_reached'
          THEN ((start_date+duration_days)::timestamp AT TIME ZONE time_zone)+interval '2160 hours'
          WHEN completed_at IS NOT NULL OR state='Completed'
          THEN coalesce(completed_at,updated_at)+interval '2160 hours' END)<=%s"""


class CampaignDataExpired(HTTPException):
    application_code = "campaign_data_expired"

    def __init__(self) -> None:
        super().__init__(
            410, "Campaign data expired after 90 days. Saved scenarios remain available."
        )


VISIBLE = "data_purged_at IS NULL AND NOT coalesce((" + DUE + "),false)"


def ensure_available(row: Row, timestamp: datetime) -> None:
    if expired(row, timestamp):
        raise CampaignDataExpired()


def _delete(db: Connection[Row], table: str, owner: Any, campaign: Any) -> int:
    # Table names are a closed internal allowlist, never request input.
    allowed = {
        "outcome_import_rows",
        "report_snapshots",
        "import_errors",
        "outcome_revisions",
        "budget_entries",
        "daily_lists",
        "outcome_imports",
        "command_receipts",
    }
    if table not in allowed:
        raise ValueError("Unsupported cleanup table.")
    if table == "command_receipts":
        cursor = db.execute(
            """DELETE FROM command_receipts WHERE ctid IN
            (SELECT ctid FROM command_receipts WHERE owner_id=%s AND
             (operation LIKE %s OR result->>'id'=%s) LIMIT %s)""",
            (owner, str(campaign) + ":%", str(campaign), BATCH),
        )
    else:
        cursor = db.execute(
            f"DELETE FROM {table} WHERE ctid IN (SELECT ctid FROM {table} WHERE owner_id=%s AND campaign_id=%s LIMIT %s)",
            (owner, campaign, BATCH),
        )
    return cursor.rowcount


def purge_one(db: Connection[Row], timestamp: datetime) -> int:
    lock = db.execute("SELECT pg_try_advisory_xact_lock(9010180) AS acquired").fetchone()
    if not lock or not lock["acquired"]:
        return 0
    candidates = db.execute(
        "SELECT id,owner_id FROM campaigns WHERE "
        + DUE
        + " ORDER BY retention_expires_at NULLS LAST,id LIMIT 10",
        (timestamp,),
    ).fetchall()
    for candidate in candidates:
        db.execute("SELECT id FROM users WHERE id=%s FOR KEY SHARE", (candidate["owner_id"],))
        row = db.execute(
            "SELECT * FROM campaigns WHERE id=%s AND owner_id=%s FOR UPDATE SKIP LOCKED",
            (candidate["id"], candidate["owner_id"]),
        ).fetchone()
        if row is None or not expired(row, timestamp):
            continue
        owner, campaign = row["owner_id"], row["id"]
        db.execute(
            """UPDATE campaigns SET name='Expired campaign',state=CASE WHEN state='Archived' THEN 'Archived' ELSE 'Completed' END,
            completed_at=coalesce(completed_at,%s),retention_expires_at=%s,purge_started_at=coalesce(purge_started_at,%s)
            WHERE id=%s AND owner_id=%s""",
            (completion(row), expires_at(row), timestamp, campaign, owner),
        )
        # Each step bounds its own deletion; later requests continue the next phase.
        for table in [
            "command_receipts",
            "outcome_import_rows",
            "report_snapshots",
            "import_errors",
            "outcome_revisions",
            "budget_entries",
        ]:
            count = _delete(db, table, owner, campaign)
            if count:
                return count
        attempts = db.execute(
            "SELECT id FROM attempts WHERE campaign_id=%s AND owner_id=%s ORDER BY id LIMIT %s",
            (campaign, owner, BATCH),
        ).fetchall()
        if attempts:
            ids = [item["id"] for item in attempts]
            db.execute(
                """UPDATE lead_call_state SET
              latest_attempt_id=CASE WHEN latest_attempt_id=ANY(%s) THEN NULL ELSE latest_attempt_id END,
              outstanding_attempt_id=CASE WHEN outstanding_attempt_id=ANY(%s) THEN NULL ELSE outstanding_attempt_id END
              WHERE campaign_id=%s AND owner_id=%s AND (latest_attempt_id=ANY(%s) OR outstanding_attempt_id=ANY(%s))""",
                (ids, ids, campaign, owner, ids, ids),
            )
            db.execute(
                "DELETE FROM attempts WHERE campaign_id=%s AND owner_id=%s AND id=ANY(%s)",
                (campaign, owner, ids),
            )
            return len(ids)
        leads = db.execute(
            """DELETE FROM leads WHERE id IN
             (SELECT id FROM leads WHERE campaign_id=%s AND owner_id=%s ORDER BY id LIMIT %s)""",
            (campaign, owner, BATCH),
        ).rowcount
        if leads:
            return leads
        for table in ["daily_lists", "outcome_imports"]:
            count = _delete(db, table, owner, campaign)
            if count:
                return count
        db.execute(
            "UPDATE campaigns SET current_import_id=NULL WHERE id=%s AND owner_id=%s",
            (campaign, owner),
        )
        db.execute("DELETE FROM imports WHERE campaign_id=%s AND owner_id=%s", (campaign, owner))
        db.execute("UPDATE audit_logs SET object_id=NULL WHERE object_id=%s", (campaign,))
        db.execute(
            "UPDATE campaigns SET data_purged_at=%s,revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s",
            (timestamp, timestamp, campaign, owner),
        )
        return 1
    return 0


def maintain(settings: Settings, timestamp: datetime) -> None:
    with connection(settings) as db:
        db.execute(
            "DELETE FROM sessions WHERE token_digest IN (SELECT token_digest FROM sessions WHERE expires_at<=%s LIMIT 500)",
            (timestamp,),
        )
        db.execute(
            "DELETE FROM reset_tokens WHERE digest IN (SELECT digest FROM reset_tokens WHERE expires_at<=%s LIMIT 500)",
            (timestamp,),
        )
        # Identity/audit expiry also progresses during an already authenticated session.
        db.execute(
            "DELETE FROM audit_logs WHERE id IN (SELECT id FROM audit_logs WHERE created_at<%s ORDER BY created_at LIMIT 500)",
            (timestamp - timedelta(days=180),),
        )
        db.execute(
            "DELETE FROM command_receipts WHERE (owner_id,operation,request_key) IN (SELECT owner_id,operation,request_key FROM command_receipts WHERE expires_at<=%s LIMIT 500)",
            (timestamp,),
        )
    # Commit ancillary cleanup before acquiring owner/campaign locks.
    with connection(settings) as db:
        purge_one(db, timestamp)
