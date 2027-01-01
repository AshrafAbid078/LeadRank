from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection

from app.config import Settings
from app.domain.budget import BudgetExceeded, charge, settlement
from app.domain.lifecycle import CALLING_STATES, end_date, local_day
from app.schemas.calling import OutcomeRequest
from app.services import calling, campaigns, idempotency

Row = dict[str, Any]


def rebuild_history(db: Connection[Row], row: Row, lead: UUID) -> None:
    scope = (row["id"], row["owner_id"], lead)
    stats = db.execute(
        """SELECT count(*) FILTER(WHERE status='settled' AND outcome<>'not_contacted')::int AS used,
                  coalesce(bool_or(outcome IN ('subscribed','not_subscribed')),false) AS terminal
           FROM attempts WHERE campaign_id=%s AND owner_id=%s AND lead_id=%s""",
        scope,
    ).fetchone()
    latest = db.execute(
        "SELECT id FROM attempts WHERE campaign_id=%s AND owner_id=%s AND lead_id=%s ORDER BY listed_on DESC LIMIT 1",
        scope,
    ).fetchone()
    pending = db.execute(
        "SELECT id FROM attempts WHERE campaign_id=%s AND owner_id=%s AND lead_id=%s AND status='pending'",
        scope,
    ).fetchone()
    last = db.execute(
        """SELECT outcome,occurred_on FROM attempts WHERE campaign_id=%s AND owner_id=%s AND lead_id=%s
           AND status='settled' AND outcome<>'not_contacted' ORDER BY occurred_on DESC,listed_on DESC LIMIT 1""",
        scope,
    ).fetchone()
    warning = db.execute(
        """SELECT EXISTS(
           SELECT 1 FROM attempts prior JOIN LATERAL
             (SELECT listed_on FROM attempts later WHERE later.campaign_id=prior.campaign_id
              AND later.owner_id=prior.owner_id AND later.lead_id=prior.lead_id AND later.listed_on>prior.listed_on
              ORDER BY later.listed_on LIMIT 1) later ON true
           WHERE prior.campaign_id=%s AND prior.owner_id=%s AND prior.lead_id=%s
             AND (prior.outcome IN ('subscribed','not_subscribed') OR
                  (prior.outcome IN ('no_response','call_failed') AND
                   prior.occurred_on+least(%s,3660000)>later.listed_on))
        ) AS invalidated""",
        (*scope, row["retry_interval_days"]),
    ).fetchone()
    assert stats is not None and warning is not None
    db.execute(
        """UPDATE lead_call_state SET used_attempts=%s,terminal=%s,last_outcome=%s,last_occurred_on=%s,
                latest_attempt_id=%s,outstanding_attempt_id=%s,history_warning=%s
           WHERE campaign_id=%s AND owner_id=%s AND lead_id=%s""",
        (
            stats["used"],
            stats["terminal"],
            last["outcome"] if last else None,
            last["occurred_on"] if last else None,
            latest["id"] if latest else None,
            pending["id"] if pending else None,
            warning["invalidated"] or stats["used"] > row["max_attempts"],
            *scope,
        ),
    )


def apply(
    db: Connection[Row], row: Row, attempt: UUID, data: OutcomeRequest, timestamp: datetime
) -> Row:
    item = db.execute(
        """SELECT a.*,d.cost_snapshot_minor FROM attempts a JOIN daily_lists d ON (d.id,d.campaign_id,d.owner_id)=(a.list_id,a.campaign_id,a.owner_id)
           WHERE a.id=%s AND a.campaign_id=%s AND a.owner_id=%s FOR UPDATE OF a""",
        (attempt, row["id"], row["owner_id"]),
    ).fetchone()
    if not item:
        raise HTTPException(404, "Attempt is unavailable.")
    if row["state"] not in CALLING_STATES:
        raise HTTPException(409, "Outcomes require an Active, Paused or Completed campaign.")
    if item["outcome"] == data.outcome and item["occurred_on"] == data.occurred_on:
        return {
            "status": "unchanged",
            "attempt_id": attempt,
            "revision": item["revision"],
            "charge_minor": item["charge_minor"],
            "campaign": campaigns.summary(row),
        }
    if item["revision"] != data.revision:
        raise HTTPException(
            409, "Attempt changed. Refresh its current revision before correcting it."
        )
    today = local_day(row, timestamp)
    if (
        data.occurred_on < item["listed_on"]
        or data.occurred_on > today
        or data.occurred_on >= end_date(row)
        or data.occurred_on < row["start_date"]
    ):
        raise HTTPException(
            422, "Occurrence date must be between listing and today, inside the calling window."
        )
    if data.outcome == "not_contacted" and data.occurred_on != item["listed_on"]:
        raise HTTPException(422, "Not contacted must use the listing date.")
    new_charge = charge(data.outcome, item["cost_snapshot_minor"], row["charge_failed_calls"])
    held = item["cost_snapshot_minor"] if item["status"] == "pending" else 0
    try:
        reserved, spent, reserved_delta, spent_delta = settlement(
            row, held_minor=held, old_charge=item["charge_minor"], new_charge=new_charge
        )
    except BudgetExceeded as exc:
        raise HTTPException(409, str(exc)) from exc
    revision = item["revision"] + 1
    db.execute(
        "UPDATE attempts SET status='settled',outcome=%s,occurred_on=%s,charge_minor=%s,revision=%s,updated_at=%s WHERE id=%s AND campaign_id=%s AND owner_id=%s",
        (
            data.outcome,
            data.occurred_on,
            new_charge,
            revision,
            timestamp,
            attempt,
            row["id"],
            row["owner_id"],
        ),
    )
    db.execute(
        "INSERT INTO outcome_revisions(attempt_id,campaign_id,owner_id,revision,outcome,occurred_on,charge_minor,changed_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            attempt,
            row["id"],
            row["owner_id"],
            revision,
            data.outcome,
            data.occurred_on,
            new_charge,
            timestamp,
        ),
    )
    db.execute(
        "INSERT INTO budget_entries(owner_id,campaign_id,attempt_id,revision,kind,reserved_delta_minor,spent_delta_minor,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            row["owner_id"],
            row["id"],
            attempt,
            revision,
            "settlement" if held else "correction",
            reserved_delta,
            spent_delta,
            timestamp,
        ),
    )
    updated = db.execute(
        "UPDATE campaigns SET reserved_minor=%s,spent_minor=%s,revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *",
        (reserved, spent, timestamp, row["id"], row["owner_id"]),
    ).fetchone()
    assert updated is not None
    rebuild_history(db, updated, item["lead_id"])
    campaigns.audit(
        db,
        row["owner_id"],
        "outcome_settled" if held else "outcome_corrected",
        row["id"],
        timestamp,
    )
    refreshed = calling.refresh(db, updated, timestamp)
    state = db.execute(
        "SELECT history_warning,used_attempts,terminal FROM lead_call_state WHERE lead_id=%s AND campaign_id=%s AND owner_id=%s",
        (item["lead_id"], row["id"], row["owner_id"]),
    ).fetchone()
    return {
        "status": "accepted",
        "attempt_id": attempt,
        "revision": revision,
        "charge_minor": new_charge,
        "reserved_delta_minor": reserved_delta,
        "spent_delta_minor": spent_delta,
        "history": state,
        "campaign": campaigns.summary(refreshed),
    }


def record(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    attempt: UUID,
    data: OutcomeRequest,
    clock: calling.Clock,
    key: str,
) -> Row:
    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        # Never serve a receipt without checking this attempt's current scope.
        if not db.execute(
            "SELECT 1 FROM attempts WHERE id=%s AND campaign_id=%s AND owner_id=%s",
            (attempt, campaign, owner),
        ).fetchone():
            raise HTTPException(404, "Attempt is unavailable.")
        operation = str(campaign) + ":outcome:" + str(attempt)
        body = data.model_dump(mode="json")
        prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
        if prior is not None:
            return prior
        result = calling.wire(apply(db, row, attempt, data, timestamp))
        idempotency.save(db, owner, operation, key, body, result, timestamp)
        return result

    return calling.run(settings, owner, campaign, clock, action)
