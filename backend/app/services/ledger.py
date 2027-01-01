from typing import Any
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection

from app.config import Settings
from app.services import calling, campaigns

Row = dict[str, Any]


def reconcile(db: Connection[Row], row: Row) -> Row:
    scope = (row["id"], row["owner_id"])
    sums = db.execute(
        "SELECT coalesce(sum(reserved_delta_minor),0)::bigint AS reserved,coalesce(sum(spent_delta_minor),0)::bigint AS spent FROM budget_entries WHERE campaign_id=%s AND owner_id=%s",
        scope,
    ).fetchone()
    holds = db.execute(
        "SELECT coalesce(sum(d.cost_snapshot_minor),0)::bigint AS held FROM attempts a JOIN daily_lists d ON (d.id,d.campaign_id,d.owner_id)=(a.list_id,a.campaign_id,a.owner_id) WHERE a.campaign_id=%s AND a.owner_id=%s AND a.status='pending'",
        scope,
    ).fetchone()
    assert sums is not None and holds is not None
    return {
        "ledger_reserved_minor": sums["reserved"],
        "ledger_spent_minor": sums["spent"],
        "pending_holds_minor": holds["held"],
        "reconciled": row["reserved_minor"] == sums["reserved"] == holds["held"]
        and row["spent_minor"] == sums["spent"],
    }


def read(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    clock: calling.Clock,
    cursor: str | None,
    limit: int,
) -> Row:
    def action(db, row, timestamp):
        binding = {"owner": str(owner), "campaign": str(campaign), "kind": "ledger"}
        position = campaigns.decode_cursor(cursor, binding)
        after = 0
        if position:
            if len(position) != 1 or type(position[0]) is not int or not 0 <= position[0] < 2**63:
                raise HTTPException(400, "Page cursor is invalid.")
            after = position[0]
        rows = db.execute(
            "SELECT id,attempt_id,revision,kind,reserved_delta_minor,spent_delta_minor,created_at FROM budget_entries WHERE campaign_id=%s AND owner_id=%s AND id>%s ORDER BY id LIMIT %s",
            (campaign, owner, after, limit + 1),
        ).fetchall()
        items = rows[:limit]
        return {
            "campaign": campaigns.summary(row),
            **reconcile(db, row),
            "items": items,
            "next_cursor": campaigns.encode_cursor(binding, [items[-1]["id"]])
            if len(rows) > limit
            else None,
        }

    return calling.run(settings, owner, campaign, clock, action)
