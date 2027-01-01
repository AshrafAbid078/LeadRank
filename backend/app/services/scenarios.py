"""Scenario snapshots contain aggregates, never customer identifiers or features."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg import Connection
from psycopg.types.json import Jsonb

from app.domain.estimates import forecast
from app.domain.lifecycle import RANKED_STATES
from app.schemas.scenarios import SaveScenario
from app.services import campaigns, idempotency

Row = dict[str, Any]
ASSUMPTIONS = [
    "Scenario estimate, not a revenue or conversion guarantee.",
    "Upper-bound unique reach from the original ranking; retries consume calling slots and budget.",
    "Historical propensity is not incremental conversion caused by calling.",
    "Calling history and remaining balances do not change this prelaunch forecast.",
]


def probabilities(db: Connection[Row], row: Row) -> list[float]:
    if row["state"] not in RANKED_STATES or row["model_version"] is None:
        raise HTTPException(409, "Score a live ranking before simulating.")
    rows = db.execute(
        "SELECT probability,model_version FROM predictions WHERE campaign_id=%s AND owner_id=%s ORDER BY rank LIMIT 50001",
        (row["id"], row["owner_id"]),
    ).fetchall()
    if not 1 <= len(rows) <= 50000 or any(
        item["model_version"] != row["model_version"] for item in rows
    ):
        raise HTTPException(409, "The ranking is unavailable or inconsistent.")
    return [item["probability"] for item in rows]


def compare(
    row: Row, values: list[float], inputs: list[dict[str, int]], timestamp: datetime
) -> Row:
    return {
        "model_version": row["model_version"],
        "ranking_revision": row["revision"],
        "as_of": timestamp,
        "assumptions": ASSUMPTIONS,
        "items": [{"inputs": item, "results": forecast(values, item)} for item in inputs],
    }


def get(db: Connection[Row], owner: UUID, identity: UUID) -> Row:
    row = db.execute(
        "SELECT * FROM scenarios WHERE id=%s AND owner_id=%s", (identity, owner)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Scenario is unavailable.")
    return row


def save(db: Connection[Row], row: Row, data: SaveScenario, key: str, timestamp: datetime) -> Row:
    owner = row["owner_id"]
    operation = str(row["id"]) + ":save_scenario"
    body = data.model_dump(mode="json")
    prior = idempotency.lookup(db, owner, operation, key, body, timestamp)
    if prior is not None:
        return get(db, owner, UUID(prior["id"]))
    if data.model_version != row["model_version"] or data.ranking_revision != row["revision"]:
        raise HTTPException(409, "The source changed. Recalculate before saving.")
    inputs = data.inputs.model_dump()
    result = forecast(probabilities(db, row), inputs)
    saved = db.execute(
        """INSERT INTO scenarios(id,owner_id,campaign_id,name,created_at,model_version,ranking_revision,inputs,results)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (
            uuid4(),
            owner,
            row["id"],
            data.name,
            timestamp,
            data.model_version,
            data.ranking_revision,
            Jsonb(inputs),
            Jsonb(result),
        ),
    ).fetchone()
    assert saved is not None
    idempotency.save(db, owner, operation, key, body, {"id": str(saved["id"])}, timestamp)
    campaigns.audit(db, owner, "scenario_saved", row["id"], timestamp)
    return saved
