import base64
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from psycopg import Connection

from app.api.dependencies import connection
from app.config import Settings
from app.context import clock, request_id
from app.schemas.campaigns import CampaignSettings
from app.services.retention import VISIBLE, ensure_available

Row = dict[str, Any]
COLUMNS = tuple(CampaignSettings.model_fields)


def get(db: Connection[Row], owner: UUID, campaign: UUID, *, lock: bool = False) -> Row:
    db.execute("SELECT id FROM users WHERE id=%s FOR KEY SHARE", (owner,))
    result = db.execute(
        "SELECT * FROM campaigns WHERE id=%s AND owner_id=%s" + (" FOR UPDATE" if lock else ""),
        (campaign, owner),
    ).fetchone()
    if not result:
        raise HTTPException(404, "Campaign is unavailable.")
    ensure_available(result, clock.get()())
    return result


def summary(row: Row) -> Row:
    result = dict(row)
    result["remaining_minor"] = row["budget_minor"] - row["reserved_minor"] - row["spent_minor"]
    result["end_date_exclusive"] = (
        row["start_date"] + timedelta(days=row["duration_days"])
    ).isoformat()
    result["allowed_actions"] = {
        "Draft": ["edit", "upload", "archive", "duplicate", "delete"],
        "Validated": ["score", "return_to_draft", "duplicate", "delete"],
        "Scored": ["activate", "ranking", "export", "return_to_draft", "duplicate", "delete"],
        "Active": [
            "pause",
            "complete",
            "daily_calls",
            "outcomes",
            "ranking",
            "export",
            "duplicate",
        ],
        "Paused": [
            "resume",
            "complete",
            "daily_calls",
            "outcomes",
            "ranking",
            "export",
            "duplicate",
        ],
        "Completed": ["daily_calls", "outcomes", "ranking", "export", "duplicate"]
        + (["archive", "delete"] if row["reserved_minor"] == 0 else []),
        "Archived": ["duplicate", "delete"],
    }.get(row["state"], ["duplicate"])
    result["demo"] = False
    # Encode once before both the first response and the JSONB replay receipt.
    # Response-model serialization otherwise turns live UTC datetimes into Z,
    # while stored strings retain +00:00.
    return jsonable_encoder(
        result, custom_encoder={datetime: lambda value: value.astimezone(UTC).isoformat()}
    )


def revision_matches(row: Row, expected: int) -> None:
    if row["revision"] != expected:
        raise HTTPException(409, "Campaign changed. Refresh before trying again.")


def audit(
    db: Connection[Row], owner: UUID, action: str, campaign: UUID, timestamp: datetime
) -> None:
    db.execute(
        "INSERT INTO audit_logs(id,actor_id,object_id,action,created_at,request_id) VALUES (%s,%s,%s,%s,%s,%s)",
        (uuid4(), owner, campaign, action, timestamp, request_id.get()),
    )


def clear_import(db: Connection[Row], row: Row) -> None:
    db.execute(
        "UPDATE campaigns SET current_import_id=NULL WHERE id=%s AND owner_id=%s",
        (row["id"], row["owner_id"]),
    )
    db.execute(
        "DELETE FROM imports WHERE campaign_id=%s AND owner_id=%s", (row["id"], row["owner_id"])
    )


def insert(db: Connection[Row], owner: UUID, data: CampaignSettings, timestamp: datetime) -> Row:
    # COLUMNS is a fixed server-side model field list, never a user-supplied SQL identifier.
    names = ",".join(COLUMNS)
    markers = ",".join(["%s"] * len(COLUMNS))
    row = db.execute(
        f"INSERT INTO campaigns(id,owner_id,{names},created_at,updated_at) VALUES (%s,%s,{markers},%s,%s) RETURNING *",
        (uuid4(), owner, *[getattr(data, field) for field in COLUMNS], timestamp, timestamp),
    ).fetchone()
    assert row is not None
    audit(db, owner, "campaign_created", row["id"], timestamp)
    return row


def detail(
    settings: Settings, owner: UUID, campaign: UUID, timestamp: datetime | Callable[[], datetime]
) -> Row:
    from app.services import calling

    with connection(settings) as db:
        row = get(db, owner, campaign, lock=True)
        timestamp = timestamp() if callable(timestamp) else timestamp
        row = calling.refresh(db, row, timestamp)
        preview = None
        if row["current_import_id"]:
            preview = db.execute(
                "SELECT * FROM imports WHERE id=%s AND campaign_id=%s AND owner_id=%s",
                (row["current_import_id"], campaign, owner),
            ).fetchone()
            if preview and not preview["accepted"] and preview["expires_at"] <= timestamp:
                clear_import(db, row)
                refreshed = db.execute(
                    "UPDATE campaigns SET revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *",
                    (timestamp, campaign, owner),
                ).fetchone()
                assert refreshed is not None
                row = refreshed
                preview = None
        result = summary(row)
        result["import_preview"] = preview
        return result


def encode_cursor(binding: Row, position: list[Any]) -> str:
    return (
        base64.urlsafe_b64encode(
            json.dumps([binding, position], default=str, separators=(",", ":")).encode()
        )
        .decode()
        .rstrip("=")
    )


def decode_cursor(value: str | None, binding: Row) -> list[Any] | None:
    if not value:
        return None
    try:
        if len(value) > 2048:
            raise ValueError
        stored, position = json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))
        if stored != binding or not isinstance(position, list):
            raise ValueError
        return position
    except (ValueError, TypeError, UnicodeError) as exc:
        raise HTTPException(400, "Page cursor is invalid or no longer matches this view.") from exc


def list_campaigns(
    settings: Settings,
    owner: UUID,
    state: str | None,
    archived: bool,
    cursor: str | None,
    limit: int,
    timestamp: datetime,
) -> Row:
    binding = {"owner": str(owner), "state": state, "archived": archived}
    position = decode_cursor(cursor, binding)
    conditions = ["owner_id=%s"]
    args: list[Any] = [owner]
    conditions.append(VISIBLE)
    args.append(timestamp)
    if state:
        conditions.append("state=%s")
        args.append(state)
    if not archived:
        conditions.append("state<>'Archived'")
    if position:
        try:
            if len(position) != 2 or not all(isinstance(value, str) for value in position):
                raise ValueError
            changed, identity = datetime.fromisoformat(position[0]), UUID(position[1])
        except (ValueError, TypeError) as exc:
            raise HTTPException(400, "Page cursor is invalid.") from exc
        conditions.append("(updated_at,id)<(%s,%s)")
        args.extend([changed, identity])
    with connection(settings) as db:
        db.execute("SELECT id FROM users WHERE id=%s FOR KEY SHARE", (owner,))
        expired = db.execute(
            """SELECT c.* FROM campaigns c JOIN imports i ON (i.id,i.campaign_id,i.owner_id)=(c.current_import_id,c.id,c.owner_id)
               WHERE c.owner_id=%s AND i.accepted=false AND i.expires_at<=%s
               ORDER BY i.expires_at LIMIT 1 FOR UPDATE OF c SKIP LOCKED""",
            (owner, timestamp),
        ).fetchone()
        if expired:
            clear_import(db, expired)
            db.execute(
                "UPDATE campaigns SET revision=revision+1 WHERE id=%s AND owner_id=%s",
                (expired["id"], owner),
            )
        rows = db.execute(
            "SELECT * FROM campaigns WHERE "
            + " AND ".join(conditions)
            + " ORDER BY updated_at DESC,id DESC LIMIT %s",
            (*args, limit + 1),
        ).fetchall()
    items = rows[:limit]
    return {
        "items": [summary(row) for row in items],
        "next_cursor": encode_cursor(binding, [items[-1]["updated_at"], items[-1]["id"]])
        if len(rows) > limit
        else None,
    }


def update(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    expected: int,
    data: dict[str, Any],
    timestamp: datetime,
) -> Row:
    with connection(settings) as db:
        row = get(db, owner, campaign, lock=True)
        revision_matches(row, expected)
        if row["state"] != "Draft":
            raise HTTPException(409, "Only Draft settings can change.")
        merged = CampaignSettings.model_validate(
            {**{field: row[field] for field in COLUMNS}, **data}
        )
        clear_import(db, row)
        assignments = ",".join(field + "=%s" for field in COLUMNS)
        result = db.execute(
            f"UPDATE campaigns SET {assignments},revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *",
            (*[getattr(merged, field) for field in COLUMNS], timestamp, campaign, owner),
        ).fetchone()
        audit(db, owner, "campaign_updated", campaign, timestamp)
        assert result is not None
        return summary(result)


def transition(
    db: Connection[Row], owner: UUID, row: Row, expected: int, target: str, timestamp: datetime
) -> Row:
    from app.services import calling

    return calling.transition(db, owner, row, expected, target, timestamp)


def delete(
    settings: Settings, owner: UUID, campaign: UUID, expected: int, timestamp: datetime
) -> None:
    with connection(settings) as db:
        row = get(db, owner, campaign, lock=True)
        revision_matches(row, expected)
        if (
            row["state"] not in {"Draft", "Validated", "Scored", "Completed", "Archived"}
            or row["reserved_minor"]
        ):
            raise HTTPException(409, "Resolve the campaign lifecycle before deletion.")
        db.execute("DELETE FROM campaigns WHERE id=%s AND owner_id=%s", (campaign, owner))
        # Receipts may contain a former campaign summary. Remove references on deletion.
        db.execute(
            "DELETE FROM command_receipts WHERE owner_id=%s AND (result->>'id'=%s OR operation LIKE %s)",
            (owner, str(campaign), str(campaign) + ":%"),
        )
        audit(db, owner, "campaign_deleted", campaign, timestamp)
