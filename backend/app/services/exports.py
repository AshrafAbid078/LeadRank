import sys
from collections.abc import Iterator
from datetime import date
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.api.dependencies import connection
from app.config import Settings
from app.services import calling, campaigns
from app.services.csv_io import csv_record, safe_text
from app.services.retention import ensure_available


def daily(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    day: date,
    clock: calling.Clock,
    *,
    template: bool = False,
) -> StreamingResponse:
    calling.run(settings, owner, campaign, clock, lambda db, row, stamp: campaigns.summary(row))
    context = connection(settings)
    db = context.__enter__()
    try:
        db.execute("SELECT id FROM users WHERE id=%s FOR KEY SHARE", (owner,))
        parent = db.execute(
            "SELECT * FROM campaigns WHERE id=%s AND owner_id=%s FOR SHARE", (campaign, owner)
        ).fetchone()
        if not parent:
            raise HTTPException(404, "Campaign is unavailable.")
        ensure_available(parent, clock())
        if not db.execute(
            "SELECT 1 FROM daily_lists WHERE campaign_id=%s AND owner_id=%s AND local_date=%s",
            (campaign, owner, day),
        ).fetchone():
            raise HTTPException(404, "No daily list exists for that date.")
        campaigns.audit(
            db,
            owner,
            "outcome_template_exported" if template else "daily_list_exported",
            campaign,
            clock(),
        )
        cursor = db.cursor(name="daily_export")
        cursor.execute(
            """SELECT a.*,l.customer_id,p.rank,p.raw_score,p.probability,p.model_version,s.history_warning
                    FROM attempts a JOIN leads l ON (l.id,l.campaign_id,l.owner_id)=(a.lead_id,a.campaign_id,a.owner_id)
                    JOIN predictions p ON p.lead_id=l.id JOIN lead_call_state s ON s.lead_id=l.id
                    WHERE a.campaign_id=%s AND a.owner_id=%s AND a.listed_on=%s ORDER BY a.slot""",
            (campaign, owner, day),
        )
    except BaseException:
        context.__exit__(*sys.exc_info())
        raise
    closed = False

    def close() -> None:
        nonlocal closed
        if not closed:
            closed = True
            try:
                cursor.close()
            finally:
                context.__exit__(None, None, None)

    def values(item: dict[str, Any]) -> list[Any]:
        if template:
            return [
                str(item["id"]),
                item["revision"],
                item["outcome"] or "",
                (item["occurred_on"] or item["listed_on"]).isoformat(),
            ]
        return [
            item["rank"],
            safe_text(item["customer_id"]),
            item["raw_score"],
            item["probability"],
            safe_text(item["model_version"]),
            item["listed_on"].isoformat(),
            str(item["id"]),
            item["revision"],
            item["attempt_sequence"],
            item["status"],
            item["outcome"] or "",
            item["occurred_on"].isoformat() if item["occurred_on"] else "",
            item["charge_minor"],
            str(item["history_warning"]).lower(),
        ]

    def stream() -> Iterator[str]:
        try:
            yield csv_record(
                ["attempt_id", "revision", "outcome", "occurred_on"]
                if template
                else [
                    "rank",
                    "customer_id",
                    "raw_score",
                    "probability",
                    "model_version",
                    "list_date",
                    "attempt_id",
                    "revision",
                    "attempt_sequence",
                    "status",
                    "outcome",
                    "occurred_on",
                    "charge_minor",
                    "history_warning",
                ]
            )
            while rows := cursor.fetchmany(500):
                yield "".join(csv_record(values(row)) for row in rows)
        finally:
            close()

    name = "outcomes" if template else "daily"
    return StreamingResponse(
        stream(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="leadrank-{name}-{day.isoformat()}.csv"'
        },
        background=BackgroundTask(close),
    )
