from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from app.api.campaigns import member, request_key, writer
from app.api.dependencies import connection
from app.schemas.calling import OutcomeRequest, ProcessRequest
from app.services import campaigns, outcome_imports, settlement
from app.services.csv_io import uploaded_csv

router = APIRouter(tags=["Outcomes"])
Row = dict[str, Any]


@router.put("/campaigns/{campaign}/attempts/{attempt}/outcome")
def outcome(
    campaign: UUID,
    attempt: UUID,
    data: OutcomeRequest,
    request: Request,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    return settlement.record(
        request.app.state.settings,
        session["owner_id"],
        campaign,
        attempt,
        data,
        request.app.state.clock,
        key,
    )


@router.get("/campaigns/{campaign}/attempts/{attempt}/history")
def history(
    campaign: UUID,
    attempt: UUID,
    request: Request,
    after_revision: int = Query(default=0, ge=0, le=2147483647),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    owner = session["owner_id"]
    with connection(request.app.state.settings) as db:
        campaigns.get(db, owner, campaign)
        if not db.execute(
            "SELECT 1 FROM attempts WHERE id=%s AND campaign_id=%s AND owner_id=%s",
            (attempt, campaign, owner),
        ).fetchone():
            raise HTTPException(404, "Attempt is unavailable.")
        rows = db.execute(
            "SELECT revision,outcome,occurred_on,charge_minor,changed_at FROM outcome_revisions WHERE attempt_id=%s AND campaign_id=%s AND owner_id=%s AND revision>%s ORDER BY revision LIMIT %s",
            (attempt, campaign, owner, after_revision, limit + 1),
        ).fetchall()
    return {
        "items": rows[:limit],
        "next_revision": rows[limit - 1]["revision"] if len(rows) > limit else None,
    }


@router.post("/campaigns/{campaign}/outcomes/import")
async def import_outcomes(
    campaign: UUID,
    request: Request,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    request.app.state.rate_limits.check("outcome_upload:" + str(session["owner_id"]), 5)
    await run_in_threadpool(
        campaigns.detail,
        request.app.state.settings,
        session["owner_id"],
        campaign,
        request.app.state.clock,
    )
    async with uploaded_csv(request) as file:
        return await run_in_threadpool(
            outcome_imports.begin,
            request.app.state.settings,
            session["owner_id"],
            campaign,
            request.app.state.clock,
            key,
            file,
        )


@router.post("/campaigns/{campaign}/outcomes/imports/{batch}/process")
def process_outcomes(
    campaign: UUID,
    batch: UUID,
    data: ProcessRequest,
    request: Request,
    session: Row = Depends(writer),
) -> Row:
    return outcome_imports.process(
        request.app.state.settings,
        session["owner_id"],
        campaign,
        batch,
        request.app.state.clock,
        data.start_record,
    )


@router.get("/campaigns/{campaign}/outcomes/imports/{batch}")
def get_import(
    campaign: UUID,
    batch: UUID,
    request: Request,
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    return outcome_imports.read(
        request.app.state.settings, session["owner_id"], campaign, batch, cursor, limit
    )
