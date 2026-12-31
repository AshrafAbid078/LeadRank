import hashlib
import json
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from psycopg import Connection
from psycopg.types.json import Jsonb


def lookup(
    db: Connection[dict[str, Any]],
    owner: UUID,
    operation: str,
    key: str,
    body: Any,
    timestamp: datetime,
) -> dict[str, Any] | None:
    db.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (str(owner) + operation + key,)
    )
    stored = db.execute(
        "SELECT * FROM command_receipts WHERE owner_id=%s AND operation=%s AND request_key=%s",
        (owner, operation, key),
    ).fetchone()
    if not stored:
        return None
    if stored["expires_at"] <= timestamp:
        db.execute(
            "DELETE FROM command_receipts WHERE owner_id=%s AND operation=%s AND request_key=%s",
            (owner, operation, key),
        )
        return None
    if stored["input_digest"] != fingerprint(body):
        raise HTTPException(409, "The request key was already used with different input.")
    return stored["result"]


def fingerprint(body: Any) -> str:
    return hashlib.sha256(
        json.dumps(jsonable_encoder(body), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def save(
    db: Connection[dict[str, Any]],
    owner: UUID,
    operation: str,
    key: str,
    body: Any,
    result: dict[str, Any],
    timestamp: datetime,
) -> None:
    db.execute(
        "INSERT INTO command_receipts(owner_id,operation,request_key,input_digest,result,expires_at) VALUES (%s,%s,%s,%s,%s,%s)",
        (
            owner,
            operation,
            key,
            fingerprint(body),
            Jsonb(jsonable_encoder(result)),
            timestamp + timedelta(hours=24),
        ),
    )
    db.execute(
        "DELETE FROM command_receipts WHERE (owner_id,operation,request_key) IN (SELECT owner_id,operation,request_key FROM command_receipts WHERE expires_at<=%s LIMIT 500)",
        (timestamp,),
    )
