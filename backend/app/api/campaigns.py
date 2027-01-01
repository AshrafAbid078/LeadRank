import sys
from collections.abc import Iterator
from datetime import datetime
from threading import BoundedSemaphore
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from psycopg import Connection
from pydantic import ValidationError
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import connection, csrf_session, current_session, now
from app.domain.lifecycle import RANKED_STATES
from app.schemas.auth import Input
from app.schemas.campaigns import (
    AcceptRequest,
    CampaignSettings,
    DeleteCampaignRequest,
    DuplicateRequest,
    TransitionRequest,
)
from app.services import calling, campaigns, idempotency, imports, monitoring, samples, scoring
from app.services.csv_io import csv_record, safe_text, uploaded_csv
from app.services.retention import ensure_available
from leadrank_model.pipeline import LinearModel

router = APIRouter(tags=["Campaigns"])
_score_slot = BoundedSemaphore(1)
Row = dict[str, Any]


def member(session: Row = Depends(current_session)) -> Row:
    if session["role"] != "registered":
        raise HTTPException(403, "Sign in with a registered account.")
    return session


def writer(session: Row = Depends(csrf_session)) -> Row:
    return member(session)


def expected_revision(if_match: str = Header(...)) -> int:
    try:
        value = if_match.strip('"')
        if not value.isascii() or not value.isdigit() or len(value) > 10:
            raise ValueError
        return int(value)
    except ValueError as exc:
        raise HTTPException(400, "Supply the current numeric revision in If-Match.") from exc


def request_key(idempotency_key: str = Header(...)) -> str:
    try:
        return str(UUID(idempotency_key))
    except ValueError as exc:
        raise HTTPException(400, "Use a UUID Idempotency-Key.") from exc


def model_for(request: Request) -> LinearModel:
    model = request.app.state.model
    if model is None:
        raise HTTPException(503, "The scoring model is unavailable.")
    return model


def read_role(session: Row) -> None:
    if session["role"] not in {"registered", "demo"}:
        raise HTTPException(403, "Sign in or open the demo.")


@router.get("/samples/leads.csv")
def sample_csv(request: Request) -> Response:
    model = model_for(request)
    return Response(
        samples.csv_sample(model),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="leadrank-sample.csv"',
            "X-LeadRank-Model-Version": model.version,
            "X-LeadRank-Schema-ID": imports.schema_id(model),
            "Cache-Control": "no-store",
        },
    )


@router.get("/campaigns")
def list_campaigns(
    request: Request,
    state: str | None = Query(default=None, max_length=20),
    include_archived: bool = False,
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(current_session),
) -> Row:
    read_role(session)
    if session["role"] == "demo":
        return {"items": [samples.campaign(model_for(request), now(request))], "next_cursor": None}
    return campaigns.list_campaigns(
        request.app.state.settings,
        session["owner_id"],
        state,
        include_archived,
        cursor,
        limit,
        now(request),
    )


@router.post("/campaigns", status_code=201)
def create_campaign(
    data: CampaignSettings,
    request: Request,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    owner, timestamp = session["owner_id"], now(request)
    body = data.model_dump(mode="json")
    with connection(request.app.state.settings) as db:
        prior = idempotency.lookup(db, owner, "create_campaign", key, body, timestamp)
        if prior is not None:
            # A deleted result must never resurrect access through a receipt.
            campaigns.get(db, owner, UUID(prior["id"]))
            return prior
        result = campaigns.summary(campaigns.insert(db, owner, data, timestamp))
        idempotency.save(db, owner, "create_campaign", key, body, result, timestamp)
        return result


@router.get("/campaigns/{campaign}")
def get_campaign(campaign: UUID, request: Request, session: Row = Depends(current_session)) -> Row:
    read_role(session)
    if session["role"] == "demo":
        if campaign != samples.DEMO_ID:
            raise HTTPException(404, "Campaign is unavailable.")
        return samples.campaign(model_for(request), now(request))
    return campaigns.detail(
        request.app.state.settings, session["owner_id"], campaign, request.app.state.clock
    )


@router.patch("/campaigns/{campaign}")
def update_campaign(
    campaign: UUID,
    data: dict[str, Any],
    request: Request,
    expected: int = Depends(expected_revision),
    session: Row = Depends(writer),
) -> Row:
    try:
        return campaigns.update(
            request.app.state.settings, session["owner_id"], campaign, expected, data, now(request)
        )
    except ValidationError as exc:
        raise HTTPException(
            422, "Check campaign settings, money units, date and time zone."
        ) from exc


@router.delete("/campaigns/{campaign}", status_code=204)
def delete_campaign(
    campaign: UUID,
    data: DeleteCampaignRequest,
    request: Request,
    expected: int = Depends(expected_revision),
    session: Row = Depends(writer),
) -> None:
    campaigns.delete(
        request.app.state.settings, session["owner_id"], campaign, expected, now(request)
    )


@router.post("/campaigns/{campaign}/duplicate", status_code=201)
def duplicate_campaign(
    campaign: UUID,
    data: DuplicateRequest,
    request: Request,
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    owner, timestamp, operation = session["owner_id"], now(request), str(campaign) + ":duplicate"
    body = data.model_dump(mode="json")
    with connection(request.app.state.settings) as db:
        row = campaigns.get(db, owner, campaign, lock=True)
        prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
        if prior is not None:
            campaigns.get(db, owner, UUID(prior["id"]))
            return prior
        settings = {name: row[name] for name in campaigns.COLUMNS}
        settings["name"] = data.name if data.name is not None else (row["name"][:113] + " (copy)")
        try:
            copied = CampaignSettings.model_validate(settings)
        except ValidationError as exc:
            raise HTTPException(422, "Choose a nonempty campaign name.") from exc
        result = campaigns.summary(campaigns.insert(db, owner, copied, timestamp))
        idempotency.save(db, owner, operation, key, body, result, timestamp)
        return result


@router.post("/campaigns/{campaign}/transitions")
def transition_campaign(
    campaign: UUID,
    data: TransitionRequest,
    request: Request,
    expected: int = Depends(expected_revision),
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    owner, operation = session["owner_id"], str(campaign) + ":transition"
    body = {**data.model_dump(), "revision": expected}

    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
        if prior is not None:
            return prior
        result = campaigns.transition(db, owner, row, expected, data.target, timestamp)
        idempotency.save(db, owner, operation, key, body, result, timestamp)
        return result

    return calling.run(request.app.state.settings, owner, campaign, request.app.state.clock, action)


@router.post("/campaigns/{campaign}/imports")
async def upload(
    campaign: UUID,
    request: Request,
    expected: int = Depends(expected_revision),
    session: Row = Depends(writer),
) -> Row:
    request.app.state.rate_limits.check("upload:" + str(session["owner_id"]), 10)
    model = model_for(request)
    # Check ownership before reading even a byte from an uploaded body.
    await run_in_threadpool(
        campaigns.detail, request.app.state.settings, session["owner_id"], campaign, now(request)
    )
    async with uploaded_csv(request) as file:
        return await run_in_threadpool(
            imports.preview,
            request.app.state.settings,
            session["owner_id"],
            campaign,
            expected,
            file,
            model,
            now(request),
        )


def find_preview(
    db: Connection[Row], owner: UUID, campaign: UUID, preview: UUID, timestamp: datetime
) -> Row:
    row = db.execute(
        "SELECT * FROM imports WHERE id=%s AND campaign_id=%s AND owner_id=%s",
        (preview, campaign, owner),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Import preview is unavailable.")
    if not row["accepted"] and row["expires_at"] <= timestamp:
        raise HTTPException(410, "Preview expired. Upload the CSV again.")
    return row


@router.get("/campaigns/{campaign}/imports/{preview}/errors")
def errors(
    campaign: UUID,
    preview: UUID,
    request: Request,
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(member),
) -> Row:
    owner = session["owner_id"]
    binding = {"owner": str(owner), "campaign": str(campaign), "preview": str(preview)}
    position = campaigns.decode_cursor(cursor, binding)
    after = 0
    if position is not None:
        if (
            len(position) != 1
            or type(position[0]) is not int
            or position[0] < 0
            or position[0] > 2**63 - 1
        ):
            raise HTTPException(400, "Page cursor is invalid.")
        after = position[0]
    with connection(request.app.state.settings) as db:
        campaigns.get(db, owner, campaign)
        find_preview(db, owner, campaign, preview, now(request))
        rows = db.execute(
            "SELECT id,record_number,column_name,code,hint FROM import_errors WHERE campaign_id=%s AND owner_id=%s AND import_id=%s AND id>%s ORDER BY id LIMIT %s",
            (campaign, owner, preview, after, limit + 1),
        ).fetchall()
    items = rows[:limit]
    return {
        "items": items,
        "next_cursor": campaigns.encode_cursor(binding, [items[-1]["id"]])
        if len(rows) > limit
        else None,
    }


@router.post("/campaigns/{campaign}/imports/{preview}/accept")
def accept(
    campaign: UUID,
    preview: UUID,
    data: AcceptRequest,
    request: Request,
    expected: int = Depends(expected_revision),
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    owner, timestamp, operation = session["owner_id"], now(request), str(campaign) + ":accept"
    body = {"preview": str(preview), "counts": data.counts.model_dump(), "revision": expected}
    model = model_for(request)
    with connection(request.app.state.settings) as db:
        row = campaigns.get(db, owner, campaign, lock=True)
        prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
        if prior is not None:
            return prior
        campaigns.revision_matches(row, expected)
        imported = find_preview(db, owner, campaign, preview, timestamp)
        if (
            row["state"] != "Draft"
            or row["current_import_id"] != preview
            or imported["campaign_revision"] != expected
        ):
            raise HTTPException(409, "This preview no longer matches the Draft.")
        if imported["model_version"] != model.version or imported["schema_id"] != imports.schema_id(
            model
        ):
            raise HTTPException(409, "The model schema changed. Upload the CSV again.")
        if imported["counts"] != data.counts.model_dump() or imported["counts"]["eligible"] == 0:
            raise HTTPException(
                409, "Review the exact exclusion counts and keep at least one eligible lead."
            )
        db.execute(
            "UPDATE imports SET accepted=true,expires_at=NULL WHERE id=%s AND campaign_id=%s AND owner_id=%s",
            (preview, campaign, owner),
        )
        result = db.execute(
            "UPDATE campaigns SET state='Validated',revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *",
            (timestamp, campaign, owner),
        ).fetchone()
        campaigns.audit(db, owner, "import_accepted", campaign, timestamp)
        assert result is not None
        output = campaigns.summary(result)
        idempotency.save(db, owner, operation, key, body, output, timestamp)
        return output


@router.post("/campaigns/{campaign}/score")
def score(
    campaign: UUID,
    data: Input,
    request: Request,
    expected: int = Depends(expected_revision),
    key: str = Depends(request_key),
    session: Row = Depends(writer),
) -> Row:
    owner, timestamp, operation = session["owner_id"], now(request), str(campaign) + ":score"
    body = {"revision": expected}
    model = model_for(request)
    request.app.state.rate_limits.check("score:" + str(owner), 5)
    with connection(request.app.state.settings) as db:
        row = campaigns.get(db, owner, campaign, lock=True)
        prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
        if prior is not None:
            return prior
        campaigns.revision_matches(row, expected)
        if row["state"] != "Validated":
            raise HTTPException(409, "Accept a reviewed import before scoring.")
        imported = find_preview(db, owner, campaign, row["current_import_id"], timestamp)
        if not imported["accepted"] or imported["schema_id"] != imports.schema_id(model):
            raise HTTPException(409, "The accepted import uses a different model schema.")
        leads = db.execute(
            "SELECT id,customer_id,features FROM leads WHERE campaign_id=%s AND owner_id=%s AND import_id=%s ORDER BY id LIMIT 50001",
            (campaign, owner, row["current_import_id"]),
        ).fetchall()
        if len(leads) != imported["counts"]["eligible"] or not 1 <= len(leads) <= 50000:
            raise HTTPException(409, "Import count is inconsistent. No ranking was saved.")
    if not _score_slot.acquire(blocking=False):
        raise HTTPException(
            429,
            "Another scoring operation is running. Retry shortly.",
            headers={"Retry-After": "5"},
        )
    try:
        try:
            predictions = scoring.compute(model, leads)
            drift = monitoring.measure(
                request.app.state.settings.model_directory,
                model,
                model.version,
                [lead["features"] for lead in leads],
                [item[1] for item in predictions],
                imported.get("quality"),
            )
        except (ValueError, OverflowError, KeyError) as exc:
            raise HTTPException(503, "Scoring failed. The accepted import is preserved.") from exc
        with connection(request.app.state.settings) as db:
            current = campaigns.get(db, owner, campaign, lock=True)
            prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
            if prior is not None:
                return prior
            campaigns.revision_matches(current, expected)
            if (
                current["state"] != "Validated"
                or current["current_import_id"] != row["current_import_id"]
            ):
                raise HTTPException(409, "Campaign changed while scoring. No ranking was saved.")
            with db.cursor() as cursor:
                for start in range(0, len(predictions), 1000):
                    cursor.executemany(
                        "INSERT INTO predictions(lead_id,owner_id,campaign_id,raw_score,probability,rank,model_version) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        [
                            (identity, owner, campaign, raw, probability, rank, model.version)
                            for identity, raw, probability, rank in predictions[
                                start : start + 1000
                            ]
                        ],
                    )
            result = db.execute(
                "UPDATE campaigns SET state='Scored',revision=revision+1,updated_at=%s,scored_at=%s,model_version=%s WHERE id=%s AND owner_id=%s RETURNING *",
                (timestamp, timestamp, model.version, campaign, owner),
            ).fetchone()
            campaigns.audit(db, owner, "campaign_scored", campaign, timestamp)
            monitoring.save(db, current, drift, timestamp)
            assert result is not None
            output = campaigns.summary(result)
            idempotency.save(db, owner, operation, key, body, output, timestamp)
            return output
    finally:
        _score_slot.release()


@router.get("/campaigns/{campaign}/ranking")
def ranking(
    campaign: UUID,
    request: Request,
    cursor: str | None = Query(default=None, max_length=2048),
    customer_id: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    session: Row = Depends(current_session),
) -> Row:
    read_role(session)
    if session["role"] == "demo":
        if campaign != samples.DEMO_ID:
            raise HTTPException(404, "Campaign is unavailable.")
        items = samples.ranking(model_for(request))
        return {
            "items": [
                row for row in items if customer_id is None or row["customer_id"] == customer_id
            ],
            "next_cursor": None,
        }
    owner = session["owner_id"]
    with connection(request.app.state.settings) as db:
        row = campaigns.get(db, owner, campaign)
        if row["state"] not in RANKED_STATES or row["model_version"] is None:
            raise HTTPException(409, "The current campaign has no ranking.")
        binding = {
            "owner": str(owner),
            "campaign": str(campaign),
            "revision": row["revision"],
            "customer_id": customer_id,
        }
        position = campaigns.decode_cursor(cursor, binding)
        after = 0
        if position is not None:
            if len(position) != 1 or type(position[0]) is not int or not 0 <= position[0] <= 50000:
                raise HTTPException(400, "Page cursor is invalid.")
            after = position[0]
        extra = " AND l.customer_id=%s" if customer_id is not None else ""
        args = (
            campaign,
            owner,
            after,
            *([customer_id] if customer_id is not None else []),
            limit + 1,
        )
        rows = db.execute(
            "SELECT p.lead_id,l.customer_id,p.raw_score,p.probability,p.rank,p.model_version FROM predictions p JOIN leads l ON (l.id,l.campaign_id,l.owner_id)=(p.lead_id,p.campaign_id,p.owner_id) WHERE p.campaign_id=%s AND p.owner_id=%s AND p.rank>%s"
            + extra
            + " ORDER BY p.rank LIMIT %s",
            args,
        ).fetchall()
    items = rows[:limit]
    return {
        "items": items,
        "next_cursor": campaigns.encode_cursor(binding, [items[-1]["rank"]])
        if len(rows) > limit
        else None,
    }


@router.get("/campaigns/{campaign}/exports/ranking.csv")
def export(campaign: UUID, request: Request, session: Row = Depends(member)) -> StreamingResponse:
    owner = session["owner_id"]
    # Acquire the snapshot before sending headers so authorization failures remain JSON errors.
    context = connection(request.app.state.settings)
    db = context.__enter__()
    try:
        db.execute("SELECT id FROM users WHERE id=%s FOR KEY SHARE", (owner,))
        row = db.execute(
            "SELECT * FROM campaigns WHERE id=%s AND owner_id=%s FOR SHARE", (campaign, owner)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Campaign is unavailable.")
        ensure_available(row, now(request))
        if row["state"] not in RANKED_STATES or row["model_version"] is None:
            raise HTTPException(409, "The current campaign has no ranking.")
        campaigns.audit(db, owner, "ranking_exported", campaign, now(request))
        cursor = db.cursor(name="ranking_export")
        cursor.execute(
            "SELECT p.rank,l.customer_id,p.raw_score,p.probability,p.model_version FROM predictions p JOIN leads l ON (l.id,l.campaign_id,l.owner_id)=(p.lead_id,p.campaign_id,p.owner_id) WHERE p.campaign_id=%s AND p.owner_id=%s ORDER BY p.rank",
            (campaign, owner),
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

    def stream() -> Iterator[str]:
        try:
            yield csv_record(["rank", "customer_id", "raw_score", "probability", "model_version"])
            while rows := cursor.fetchmany(500):
                yield "".join(
                    csv_record(
                        [
                            record["rank"],
                            safe_text(record["customer_id"]),
                            record["raw_score"],
                            record["probability"],
                            safe_text(record["model_version"]),
                        ]
                    )
                    for record in rows
                )
        finally:
            close()

    return StreamingResponse(
        stream(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="leadrank-ranking.csv"'},
        background=BackgroundTask(close),
    )
