from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse

from app.api.campaigns import member, request_key, writer
from app.schemas.auth import Input
from app.services import daily_lists, exports, ledger

router = APIRouter(tags=["Daily calling"])
Row = dict[str, Any]


@router.post("/campaigns/{campaign}/daily-lists", status_code=201)
def generate(
    campaign: UUID,
    data: Input,
    request: Request,
    response: Response,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    result, created = daily_lists.generate(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, key
    )
    response.status_code = 201 if created else 200
    return result


@router.get("/campaigns/{campaign}/daily-lists/{day}")
def read(
    campaign: UUID,
    day: date,
    request: Request,
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    return daily_lists.read(
        request.app.state.settings,
        session["owner_id"],
        campaign,
        day,
        request.app.state.clock,
        cursor,
        limit,
    )


@router.get("/campaigns/{campaign}/ledger")
def budget_ledger(
    campaign: UUID,
    request: Request,
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    return ledger.read(
        request.app.state.settings,
        session["owner_id"],
        campaign,
        request.app.state.clock,
        cursor,
        limit,
    )


@router.get("/campaigns/{campaign}/exports/daily.csv")
def daily_export(
    campaign: UUID, date: date, request: Request, session: Row = Depends(member)
) -> StreamingResponse:
    return exports.daily(
        request.app.state.settings, session["owner_id"], campaign, date, request.app.state.clock
    )


@router.get("/campaigns/{campaign}/outcomes/template.csv")
def outcome_template(
    campaign: UUID, date: date, request: Request, session: Row = Depends(member)
) -> StreamingResponse:
    return exports.daily(
        request.app.state.settings,
        session["owner_id"],
        campaign,
        date,
        request.app.state.clock,
        template=True,
    )
