import csv
import hashlib
import io
import re
from collections import Counter
from typing import Any, BinaryIO
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg import Connection
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from app.api.dependencies import connection
from app.config import Settings
from app.domain.lifecycle import CALLING_STATES
from app.schemas.calling import BulkOutcomeRequest, OutcomeRequest
from app.services import calling, campaigns, settlement
from app.services.csv_io import MAX_ROWS, strict_lines

Row = dict[str, Any]
FIELDS = {"attempt_id", "revision", "outcome", "occurred_on"}


def parse(file: BinaryIO) -> tuple[str, list[Row]]:
    digest = hashlib.sha256()
    while chunk := file.read(1024 * 1024):
        digest.update(chunk)
    file.seek(0)
    text = io.TextIOWrapper(file, encoding="utf-8-sig", newline="")
    rows: list[Row] = []
    seen: Counter[str] = Counter()
    try:
        reader = csv.reader(strict_lines(text), strict=True)
        header = next(reader, None)
        if not header:
            raise ValueError
        header = [cell.strip() for cell in header]
        if len(header) != 4 or set(header) != FIELDS:
            raise ValueError
        for record, values in enumerate(reader, 2):
            if record - 1 > MAX_ROWS:
                raise HTTPException(413, "Outcome CSV exceeds 50,000 records.")
            if len(values) != 4:
                raise ValueError
            raw = {name: value.strip() for name, value in zip(header, values, strict=True)}
            try:
                identity = str(UUID(raw["attempt_id"]))
                seen[identity] += 1
            except ValueError:
                identity = None
            try:
                if not re.fullmatch(r"[0-9]{1,10}", raw["revision"]):
                    raise ValueError
                data = BulkOutcomeRequest.model_validate({**raw, "revision": int(raw["revision"])})
                payload = data.model_dump(mode="json")
                result = None
            except (ValidationError, ValueError):
                payload = None
                result = {
                    "code": "invalid_input",
                    "detail": "Use an attempt UUID, whole revision, supported outcome and ISO occurrence date.",
                }
            rows.append(
                {
                    "record_number": record,
                    "identity": identity,
                    "payload": payload,
                    "result": result,
                }
            )
        if not rows:
            raise ValueError
        for row in rows:
            if row["identity"] and seen[row["identity"]] > 1:
                row["payload"] = None
                row["result"] = {
                    "code": "duplicate_attempt",
                    "detail": "Every repeated attempt in this file is rejected.",
                }
        return digest.hexdigest(), rows
    except (UnicodeError, csv.Error, ValueError) as exc:
        raise HTTPException(
            400, "Outcome CSV structure or encoding is invalid. No outcomes were changed."
        ) from exc
    finally:
        text.detach()


def overview(
    db: Connection[Row],
    owner: UUID,
    campaign: UUID,
    batch: UUID,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> Row:
    parent = db.execute(
        "SELECT id,created_at FROM outcome_imports WHERE id=%s AND campaign_id=%s AND owner_id=%s",
        (batch, campaign, owner),
    ).fetchone()
    if not parent:
        raise HTTPException(404, "Outcome import is unavailable.")
    counts = db.execute(
        """SELECT count(*)::int AS total,count(*) FILTER(WHERE status='accepted')::int AS accepted,
               count(*) FILTER(WHERE status='unchanged')::int AS unchanged,count(*) FILTER(WHERE status='rejected')::int AS rejected,
               count(*) FILTER(WHERE status='pending')::int AS pending,
               min(record_number) FILTER(WHERE status='pending') AS next_pending_record
        FROM outcome_import_rows WHERE import_id=%s AND campaign_id=%s AND owner_id=%s""",
        (batch, campaign, owner),
    ).fetchone()
    binding = {"owner": str(owner), "campaign": str(campaign), "batch": str(batch)}
    position = campaigns.decode_cursor(cursor, binding)
    after = 1
    if position:
        if len(position) != 1 or type(position[0]) is not int or not 1 <= position[0] <= 50001:
            raise HTTPException(400, "Page cursor is invalid.")
        after = position[0]
    records = db.execute(
        "SELECT record_number,status,result FROM outcome_import_rows WHERE import_id=%s AND campaign_id=%s AND owner_id=%s AND record_number>%s ORDER BY record_number LIMIT %s",
        (batch, campaign, owner, after, limit + 1),
    ).fetchall()
    items = records[:limit]
    assert counts is not None
    return calling.wire(
        {
            "id": batch,
            "counts": {
                key: counts[key]
                for key in ("total", "accepted", "unchanged", "rejected", "pending")
            },
            "next_pending_record": counts["next_pending_record"],
            "complete": counts["pending"] == 0,
            "items": items,
            "next_cursor": campaigns.encode_cursor(binding, [items[-1]["record_number"]])
            if len(records) > limit
            else None,
        }
    )


def begin(
    settings: Settings, owner: UUID, campaign: UUID, clock: calling.Clock, key: str, file: BinaryIO
) -> Row:
    file_digest, rows = parse(file)

    def action(db, row, timestamp):
        prior = db.execute(
            "SELECT id,file_digest FROM outcome_imports WHERE campaign_id=%s AND owner_id=%s AND request_key=%s",
            (campaign, owner, key),
        ).fetchone()
        if prior:
            if prior["file_digest"] != file_digest:
                raise HTTPException(409, "This request key was already used with a different file.")
            return {"id": prior["id"]}
        if row["state"] not in CALLING_STATES:
            raise HTTPException(
                409, "Outcome imports require an Active, Paused or Completed campaign."
            )
        batch = uuid4()
        db.execute(
            "INSERT INTO outcome_imports(id,owner_id,campaign_id,request_key,file_digest,created_at) VALUES (%s,%s,%s,%s,%s,%s)",
            (batch, owner, campaign, key, file_digest, timestamp),
        )
        with db.cursor() as cursor:
            for start in range(0, len(rows), 1000):
                cursor.executemany(
                    "INSERT INTO outcome_import_rows(import_id,campaign_id,owner_id,record_number,payload,status,result) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    [
                        (
                            batch,
                            campaign,
                            owner,
                            item["record_number"],
                            Jsonb(item["payload"]) if item["payload"] else None,
                            "rejected" if item["result"] else "pending",
                            Jsonb(item["result"]) if item["result"] else None,
                        )
                        for item in rows[start : start + 1000]
                    ],
                )
        campaigns.audit(db, owner, "outcome_import_started", campaign, timestamp)
        return {"id": batch}

    result = calling.run(settings, owner, campaign, clock, action)
    return process(settings, owner, campaign, UUID(str(result["id"])), clock, 2)


def process(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    batch: UUID,
    clock: calling.Clock,
    start_record: int,
) -> Row:
    # An explicit 200-record range makes retrying this chunk safe after an ambiguous response.
    with connection(settings) as db:
        campaigns.get(db, owner, campaign)
        overview(db, owner, campaign, batch, limit=1)
        positions = db.execute(
            "SELECT record_number FROM outcome_import_rows WHERE import_id=%s AND campaign_id=%s AND owner_id=%s AND record_number>=%s AND record_number<%s AND status='pending' ORDER BY record_number LIMIT 200",
            (batch, campaign, owner, start_record, start_record + 200),
        ).fetchall()
    # Reuse a connection, but commit every record independently in original file order.
    with connection(settings) as db:
        for position in positions:
            with db.transaction():
                row = campaigns.get(db, owner, campaign, lock=True)
                timestamp = clock()
                row = calling.refresh(db, row, timestamp)
                item = db.execute(
                    "SELECT payload,status FROM outcome_import_rows WHERE import_id=%s AND campaign_id=%s AND owner_id=%s AND record_number=%s FOR UPDATE",
                    (batch, campaign, owner, position["record_number"]),
                ).fetchone()
                if not item or item["status"] != "pending":
                    continue
                try:
                    with db.transaction():
                        data = BulkOutcomeRequest.model_validate(item["payload"])
                        result = settlement.apply(
                            db,
                            row,
                            data.attempt_id,
                            OutcomeRequest.model_validate(data.model_dump(exclude={"attempt_id"})),
                            timestamp,
                        )
                        status = result["status"]
                        safe_result = {
                            "revision": result["revision"],
                            "charge_minor": result["charge_minor"],
                        }
                except HTTPException as exc:
                    status = "rejected"
                    safe_result = {
                        "code": {
                            404: "unavailable_attempt",
                            409: "conflict",
                            422: "invalid_date",
                        }.get(exc.status_code, "rejected"),
                        "detail": str(exc.detail),
                    }
                db.execute(
                    "UPDATE outcome_import_rows SET status=%s,result=%s,payload=NULL WHERE import_id=%s AND campaign_id=%s AND owner_id=%s AND record_number=%s",
                    (status, Jsonb(safe_result), batch, campaign, owner, position["record_number"]),
                )
    with connection(settings) as db:
        campaigns.get(db, owner, campaign)
        return overview(db, owner, campaign, batch)


def read(
    settings: Settings, owner: UUID, campaign: UUID, batch: UUID, cursor: str | None, limit: int
) -> Row:
    with connection(settings) as db:
        campaigns.get(db, owner, campaign)
        return overview(db, owner, campaign, batch, cursor=cursor, limit=limit)
