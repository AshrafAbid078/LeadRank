from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from psycopg import Connection

from app.api.dependencies import connection
from app.config import Settings
from app.domain.lifecycle import automatic_reason, end_date, local_day
from app.services import campaigns

Row = dict[str, Any]
Clock = Callable[[], datetime]


def wire(value: Any) -> Any:
    return jsonable_encoder(
        value, custom_encoder={datetime: lambda stamp: stamp.astimezone(UTC).isoformat()}
    )


def next_work(db: Connection[Row], row: Row, timestamp: datetime) -> date | None:
    today = local_day(row, timestamp)
    next_list_day = max(today, row["start_date"])
    if next_list_day >= end_date(row):
        return None
    if db.execute(
        "SELECT 1 FROM daily_lists WHERE campaign_id=%s AND owner_id=%s AND local_date=%s",
        (row["id"], row["owner_id"], next_list_day),
    ).fetchone():
        if next_list_day >= end_date(row) - timedelta(days=1):
            return None
        next_list_day += timedelta(days=1)
    due = db.execute(
        """SELECT min(CASE WHEN s.used_attempts=0 THEN %s::date
                   WHEN s.last_occurred_on+least(c.retry_interval_days,3660000)<c.start_date+c.duration_days
                   THEN greatest(%s::date,s.last_occurred_on+least(c.retry_interval_days,3660000)) END) AS next_due
           FROM lead_call_state s JOIN campaigns c ON (c.id,c.owner_id)=(s.campaign_id,s.owner_id)
           WHERE s.campaign_id=%s AND s.owner_id=%s AND s.outstanding_attempt_id IS NULL
                 AND NOT s.terminal AND s.used_attempts<c.max_attempts
                 AND (s.used_attempts=0 OR s.last_outcome IN ('no_response','call_failed'))""",
        (next_list_day, next_list_day, row["id"], row["owner_id"]),
    ).fetchone()
    return due["next_due"] if due else None


def refresh(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
    row["local_date"] = local_day(row, timestamp)
    if row["state"] not in {"Active", "Paused"}:
        return row
    reason = automatic_reason(row, local_day(row, timestamp), next_work(db, row, timestamp))
    if reason is None:
        return row
    updated = db.execute(
        """UPDATE campaigns SET state='Completed',completion_reason=%s,completed_at=%s,
                  revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *""",
        (reason, timestamp, timestamp, row["id"], row["owner_id"]),
    ).fetchone()
    assert updated is not None
    updated["local_date"] = local_day(updated, timestamp)
    campaigns.audit(db, row["owner_id"], "campaign_completed_" + reason, row["id"], timestamp)
    return updated


def run(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    clock: Clock,
    action: Callable[[Connection[Row], Row, datetime], Row],
) -> Row:
    error = None
    result = None
    with connection(settings) as db:
        row = campaigns.get(db, owner, campaign, lock=True)
        timestamp = clock()
        row = refresh(db, row, timestamp)
        try:
            with db.transaction():
                result = action(db, row, timestamp)
        except HTTPException as exc:
            error = exc
    if error is not None:
        raise error
    assert result is not None
    return wire(result)


def transition(
    db: Connection[Row], owner: UUID, row: Row, expected: int, target: str, timestamp: datetime
) -> Row:
    campaigns.revision_matches(row, expected)
    allowed = {
        "Draft": {"Archived"},
        "Validated": {"Draft"},
        "Scored": {"Draft", "Active"},
        "Active": {"Paused", "Completed"},
        "Paused": {"Active", "Completed"},
        "Completed": {"Archived"},
        "Archived": set(),
    }
    if target not in allowed[row["state"]]:
        raise HTTPException(409, "That transition is unavailable in the current state.")
    if target == "Active" and local_day(row, timestamp) >= end_date(row):
        raise HTTPException(409, "The campaign calling window has ended.")
    if target == "Archived" and row["reserved_minor"] != 0:
        raise HTTPException(409, "Settle or release every held attempt before archiving.")
    if target == "Draft":
        campaigns.clear_import(db, row)
    if target == "Active" and row["state"] == "Scored":
        db.execute(
            """INSERT INTO lead_call_state(lead_id,campaign_id,owner_id)
               SELECT lead_id,campaign_id,owner_id FROM predictions WHERE campaign_id=%s AND owner_id=%s""",
            (row["id"], owner),
        )
    result = db.execute(
        """UPDATE campaigns SET state=%s,revision=revision+1,updated_at=%s,
             activated_at=CASE WHEN %s='Active' THEN coalesce(activated_at,%s) ELSE activated_at END,
             completed_at=CASE WHEN %s='Completed' THEN %s ELSE completed_at END,
             completion_reason=CASE WHEN %s='Completed' THEN 'closed_by_user' ELSE completion_reason END,
             model_version=CASE WHEN %s='Draft' THEN NULL ELSE model_version END,
             scored_at=CASE WHEN %s='Draft' THEN NULL ELSE scored_at END
           WHERE id=%s AND owner_id=%s RETURNING *""",
        (
            target,
            timestamp,
            target,
            timestamp,
            target,
            timestamp,
            target,
            target,
            target,
            row["id"],
            owner,
        ),
    ).fetchone()
    assert result is not None
    campaigns.audit(db, owner, "campaign_" + target.lower(), row["id"], timestamp)
    return campaigns.summary(refresh(db, result, timestamp))
