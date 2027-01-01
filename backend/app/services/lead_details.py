"""Authorized lead details with verified pinned-version additive explanations."""

from math import isclose, isfinite
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection

from leadrank_model.pipeline import LinearModel

Row = dict[str, Any]


def read(db: Connection[Row], campaign: Row, lead: UUID) -> Row:
    if campaign["model_version"] is None:
        raise HTTPException(409, "The campaign has no ranking.")
    row = db.execute(
        """SELECT l.id AS lead_id,l.customer_id,l.features,p.rank,p.raw_score,p.probability,p.model_version,
                  s.used_attempts,s.terminal,s.history_warning
           FROM leads l JOIN predictions p ON (p.lead_id,p.campaign_id,p.owner_id)=(l.id,l.campaign_id,l.owner_id)
           LEFT JOIN lead_call_state s ON (s.lead_id,s.campaign_id,s.owner_id)=(l.id,l.campaign_id,l.owner_id)
           WHERE l.id=%s AND l.campaign_id=%s AND l.owner_id=%s""",
        (lead, campaign["id"], campaign["owner_id"]),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Lead is unavailable.")
    return row


def explanation(row: Row, model: LinearModel | None) -> Row:
    unavailable = {
        "available": False,
        "model_version": row["model_version"],
        "reason": "The pinned explanation model is unavailable. The stored ranking remains readable.",
    }
    if model is None or model.version != row["model_version"]:
        return unavailable
    try:
        result = model.explain(row["features"], version=row["model_version"])
        raw, probabilities = model.score([row["features"]])
        values = [result["base_value"], result["raw_score"], *result["contributions"].values()]
        if not all(isfinite(value) for value in values) or not all(
            isclose(left, right, rel_tol=1e-10, abs_tol=1e-10)
            for left, right in [
                (raw[0], row["raw_score"]),
                (probabilities[0], row["probability"]),
                (result["base_value"] + sum(result["contributions"].values()), row["raw_score"]),
            ]
        ):
            raise ValueError("Explanation parity failed.")
    except (KeyError, ValueError, OverflowError, TypeError):
        return {
            **unavailable,
            "reason": "Explanation verification failed. No attribution is displayed.",
        }
    return {
        "available": True,
        **result,
        "model_version": row["model_version"],
        "class_label": "Subscribed",
        "interpretation": "Additive raw log-odds influences relative to the frozen background. Not causal effects or calibrated percentage-point contributions.",
    }
