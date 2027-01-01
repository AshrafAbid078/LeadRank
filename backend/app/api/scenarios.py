from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from psycopg import Connection

from app.api.campaigns import member, read_role, request_key, writer
from app.api.dependencies import connection, csrf_session, current_session, now
from app.schemas.scenarios import CompareRequest, SaveScenario
from app.services import calling, campaign_estimates, campaigns, lead_details, samples, scenarios

router = APIRouter(tags=["Explanations and scenarios"])
Row = dict[str, Any]


@router.get("/campaigns/{campaign}/estimates")
def estimates(campaign: UUID, request: Request, session: Row = Depends(member)) -> Row:
    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        if row["model_version"] is None:
            raise HTTPException(409, "The campaign has no ranking.")
        return campaign_estimates.metrics(db, row, timestamp)

    return calling.run(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, action
    )


def demo_row(request: Request, campaign: UUID) -> Row:
    if campaign != samples.DEMO_ID:
        raise HTTPException(404, "Campaign is unavailable.")
    model = request.app.state.model
    if model is None:
        raise HTTPException(503, "The sample model is unavailable.")
    return samples.campaign(model, now(request))


@router.get("/campaigns/{campaign}/leads/{lead}")
@router.get("/campaigns/{campaign}/leads/{lead}/explanation")
def detail(
    campaign: UUID, lead: UUID, request: Request, session: Row = Depends(current_session)
) -> Row:
    read_role(session)
    model = request.app.state.model
    if session["role"] == "demo":
        demo_row(request, campaign)
        row = next((item for item in samples.ranking(model) if item["lead_id"] == lead), None)
        if row is None:
            raise HTTPException(404, "Lead is unavailable.")
        row["features"] = next(
            item["features"] for item in samples.rows(model) if item["id"] == lead
        )
        row.update(used_attempts=0, terminal=False, history_warning=False)
        return {**row, "explanation": lead_details.explanation(row, model)}

    def action(db: Connection[Row], parent: Row, timestamp: datetime) -> Row:
        row = lead_details.read(db, parent, lead)
        return {**row, "explanation": lead_details.explanation(row, model)}

    return calling.run(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, action
    )


@router.post("/campaigns/{campaign}/simulate")
def simulate(
    campaign: UUID, data: CompareRequest, request: Request, session: Row = Depends(csrf_session)
) -> Row:
    read_role(session)
    inputs = [item.model_dump() for item in data.scenarios]
    if session["role"] == "demo":
        row = demo_row(request, campaign)
        return scenarios.compare(
            row,
            [item["probability"] for item in samples.ranking(request.app.state.model)],
            inputs,
            now(request),
        )

    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        return scenarios.compare(row, scenarios.probabilities(db, row), inputs, timestamp)

    return calling.run(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, action
    )


@router.post("/campaigns/{campaign}/scenarios", status_code=201)
def save(
    campaign: UUID,
    data: SaveScenario,
    request: Request,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        return scenarios.save(db, row, data, key, timestamp)

    return calling.run(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, action
    )


@router.get("/scenarios")
def listing(
    request: Request,
    cursor: str | None = Query(None, max_length=2048),
    limit: int = Query(50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    owner = session["owner_id"]
    binding = {"owner": str(owner), "resource": "scenarios"}
    position = campaigns.decode_cursor(cursor, binding)
    after = None
    after_time = None
    if position is not None:
        if len(position) != 2 or not all(isinstance(value, str) for value in position):
            raise HTTPException(400, "Page cursor is invalid.")
        try:
            after_time = datetime.fromisoformat(position[0])
            if after_time.tzinfo is None:
                raise ValueError
            after = UUID(position[1])
        except ValueError as exc:
            raise HTTPException(400, "Page cursor is invalid.") from exc
    with connection(request.app.state.settings) as db:
        rows = db.execute(
            "SELECT * FROM scenarios WHERE owner_id=%s AND (%s::timestamptz IS NULL OR (created_at,id)<(%s,%s)) ORDER BY created_at DESC,id DESC LIMIT %s",
            (owner, after_time, after_time, after, limit + 1),
        ).fetchall()
    items = rows[:limit]
    return {
        "items": calling.wire(items),
        "next_cursor": campaigns.encode_cursor(
            binding, [items[-1]["created_at"].isoformat(), str(items[-1]["id"])]
        )
        if len(rows) > limit
        else None,
    }


@router.get("/scenarios/{identity}")
def saved(identity: UUID, request: Request, session: Row = Depends(member)) -> Row:
    with connection(request.app.state.settings) as db:
        return calling.wire(scenarios.get(db, session["owner_id"], identity))


@router.delete("/scenarios/{identity}", status_code=204)
def delete(identity: UUID, request: Request, session: Row = Depends(writer)) -> None:
    with connection(request.app.state.settings) as db:
        scenarios.get(db, session["owner_id"], identity)
        db.execute(
            "DELETE FROM scenarios WHERE id=%s AND owner_id=%s", (identity, session["owner_id"])
        )
