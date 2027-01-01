from datetime import date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from psycopg import Connection

from app.api.campaigns import member, read_role, request_key, writer
from app.api.dependencies import connection, current_session, now
from app.schemas.auth import Input
from app.services import calling, campaigns, model_analytics, reports, samples
from app.services.report_documents import as_csv, as_pdf

router = APIRouter(tags=["Analytics"])
Row = dict[str, Any]


@router.get("/dashboard")
def dashboard(
    request: Request,
    date_from: date | None = None,
    date_to: date | None = None,
    session: Row = Depends(current_session),
) -> Row:
    read_role(session)
    if session["role"] == "demo":
        model = request.app.state.model
        if model is None:
            raise HTTPException(503, "The sample model is unavailable.")
        return {
            "as_of": now(request),
            "demo": True,
            "cohort": "Synthetic sample campaign only; no actual calling outcomes.",
            "campaigns": 1,
            "states": [{"state": "Scored", "count": 1}],
            "balances": {
                "budget_minor": "100000",
                "spent_minor": "0",
                "reserved_minor": "0",
                "remaining_minor": "100000",
            },
            "rates": {
                "subscribed": 0,
                "not_subscribed": 0,
                "final_customers": 0,
                "listed_customers": 0,
                "coverage": None,
                "observed_conversion": None,
                "coverage_reason": "No listed customers.",
                "conversion_reason": "No final outcomes.",
            },
            "conflicting_final_customers": 0,
            "held_customers": 0,
            "recent_campaigns": [samples.campaign(model, now(request))],
        }
    return reports.dashboard(
        request.app.state.settings, session["owner_id"], now(request), date_from, date_to
    )


@router.get("/models")
def model_overview(request: Request, session: Row = Depends(current_session)) -> Row:
    read_role(session)
    return model_analytics.overview(
        request.app.state.settings.model_directory, request.app.state.model
    )


@router.get("/models/{version}/documents/{kind}")
def document(
    version: str, kind: str, request: Request, session: Row = Depends(current_session)
) -> Row:
    read_role(session)
    return model_analytics.document(
        request.app.state.settings.model_directory, request.app.state.model, version, kind
    )


@router.get("/campaigns/{campaign}/monitoring")
def monitoring(campaign: UUID, request: Request, session: Row = Depends(member)) -> Row:
    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        return reports.build(
            db, row, request.app.state.settings, request.app.state.model, timestamp
        )

    return calling.run(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, action
    )


@router.post("/campaigns/{campaign}/reports", status_code=201)
def create(
    campaign: UUID,
    data: Input,
    request: Request,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        return reports.save(
            db, row, request.app.state.settings, request.app.state.model, key, timestamp
        )

    return calling.run(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock, action
    )


@router.get("/campaigns/{campaign}/reports")
def listing(
    campaign: UUID,
    request: Request,
    after: str | None = Query(None, max_length=2048),
    limit: int = Query(50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    binding = {"owner": str(session["owner_id"]), "campaign": str(campaign), "resource": "reports"}
    position = campaigns.decode_cursor(after, binding)
    after_time = None
    after_id = None
    if position is not None:
        try:
            if len(position) != 2 or not all(isinstance(value, str) for value in position):
                raise ValueError
            after_time = datetime.fromisoformat(position[0])
            after_id = UUID(position[1])
            if after_time.tzinfo is None:
                raise ValueError
        except ValueError as exc:
            raise HTTPException(400, "Report cursor is invalid.") from exc
    with connection(request.app.state.settings) as db:
        campaigns.get(db, session["owner_id"], campaign)
        rows = db.execute(
            "SELECT id,created_at,payload->>'model_version' AS model_version FROM report_snapshots WHERE campaign_id=%s AND owner_id=%s AND (%s::timestamptz IS NULL OR (created_at,id)<(%s,%s)) ORDER BY created_at DESC,id DESC LIMIT %s",
            (campaign, session["owner_id"], after_time, after_time, after_id, limit + 1),
        ).fetchall()
    return {
        "items": calling.wire(rows[:limit]),
        "next_after": campaigns.encode_cursor(
            binding, [rows[limit - 1]["created_at"].isoformat(), str(rows[limit - 1]["id"])]
        )
        if len(rows) > limit
        else None,
    }


@router.get("/campaigns/{campaign}/reports/{identity}")
def get(campaign: UUID, identity: UUID, request: Request, session: Row = Depends(member)) -> Row:
    with connection(request.app.state.settings) as db:
        return reports.get(db, session["owner_id"], campaign, identity)


@router.get("/campaigns/{campaign}/exports/report.{kind}")
def export(
    campaign: UUID, kind: str, report_id: UUID, request: Request, session: Row = Depends(member)
) -> Response:
    if kind not in {"csv", "pdf"}:
        raise HTTPException(404, "Export is unavailable.")
    with connection(request.app.state.settings) as db:
        payload = reports.get(db, session["owner_id"], campaign, report_id)
        campaigns.audit(db, session["owner_id"], "report_exported_" + kind, campaign, now(request))
    return Response(
        as_csv(payload) if kind == "csv" else as_pdf(payload),
        media_type="text/csv" if kind == "csv" else "application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="leadrank-report.{kind}"',
            "X-LeadRank-Report-ID": str(report_id),
        },
    )
