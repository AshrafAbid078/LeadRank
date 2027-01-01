"""Version-bound aggregate monitoring; no customer rows persist in snapshots."""

from datetime import datetime
from pathlib import Path
from typing import Any

from psycopg import Connection
from psycopg.types.json import Jsonb

from app.services import model_analytics
from leadrank_model.monitoring import histogram, variation
from leadrank_model.pipeline import LinearModel

Row = dict[str, Any]


def measure(
    directory: Path | None,
    model: LinearModel | None,
    version: str,
    features: list[Row],
    scores: list[float],
    quality: Row | None,
) -> Row:
    result: Row = {
        "model_version": version,
        "sample_size": len(features),
        "cohort": "Distinct eligible customers in the pinned ranking.",
        "input_quality": quality,
        "reference_digest": None,
        "available": False,
        "features": [],
        "prediction": None,
        "triage_note": "Unvalidated review prompts only: TV >= 0.10 or missing/unknown change >= 5 percentage points, at least 100 scored rows. No automatic retraining.",
    }
    try:
        reference = model_analytics.reference(directory, model, version)
    except (OSError, ValueError, KeyError, TypeError):
        return {**result, "reason": "Matching verified monitoring reference is unavailable."}
    data = reference["data"]
    result["reference_digest"] = reference["digest"]
    if not features or len(features) != len(scores):
        return {**result, "reason": "No live scored population."}
    if (
        set(data["features"]) != set(features[0])
        or not data["training_rows"]
        or not data["validation_rows"]
    ):
        return {**result, "reason": "Reference schema or population is invalid."}

    def comparison(field: str, values: list[Any], baseline: Row) -> Row:
        edges = baseline.get("edges")
        current = histogram(values, field, edges)
        counts = baseline["counts"]
        total, reference_total = sum(current.values()), sum(counts.values())
        tv = variation(current, counts)
        return {
            "field": field,
            "edges": edges,
            "current_total": total,
            "reference_total": reference_total,
            "total_variation": tv,
            "review_suggested": tv >= 0.10 if tv is not None and total >= 100 else None,
            "context": "Small sample; no automated drift flag."
            if total < 100
            else "Unvalidated triage prompt.",
            "bins": [
                {
                    "label": key,
                    "current_count": current.get(key, 0),
                    "reference_count": counts.get(key, 0),
                    "current_share": current.get(key, 0) / total if total else None,
                    "reference_share": counts.get(key, 0) / reference_total
                    if reference_total
                    else None,
                }
                for key in sorted(set(current) | set(counts))
            ],
        }

    for field, baseline in data["features"].items():
        item = comparison(field, [row.get(field) for row in features], baseline)
        if item["reference_total"] != data["training_rows"]:
            return {
                **result,
                "features": [],
                "reason": "Reference feature counts do not reconcile.",
            }
        observed = quality["fields"].get(field) if quality else None
        examined = quality["rows_examined"] if quality else 0
        item["input_quality"] = {
            "available": False,
            "reason": "Pre-exclusion quality was not recorded for this import.",
        }
        if observed is not None and examined:
            missing = observed["missing"] / examined
            unknown = observed["unknown"] / examined
            md = missing - baseline["missing"] / data["training_rows"]
            ud = unknown - baseline["unknown"] / data["training_rows"]
            item["input_quality"] = {
                "available": True,
                "rows_examined": examined,
                **observed,
                "missing_rate": missing,
                "unknown_rate": unknown,
                "missing_change": md,
                "unknown_change": ud,
                "review_suggested": abs(md) >= 0.05 or abs(ud) >= 0.05
                if len(features) >= 100
                else None,
            }
        result["features"].append(item)
    result["prediction"] = comparison("raw_score", scores, data["prediction"])
    if result["prediction"]["reference_total"] != data["validation_rows"]:
        return {
            **result,
            "features": [],
            "prediction": None,
            "reason": "Reference prediction counts do not reconcile.",
        }
    return {**result, "available": True, "reason": None, "reference_format": data["format"]}


def save(db: Connection[Row], row: Row, payload: Row, timestamp: datetime) -> None:
    db.execute(
        """INSERT INTO monitoring_snapshots(campaign_id,owner_id,import_id,model_version,measured_at,payload)
           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(campaign_id) DO UPDATE
           SET import_id=excluded.import_id,model_version=excluded.model_version,measured_at=excluded.measured_at,payload=excluded.payload""",
        (
            row["id"],
            row["owner_id"],
            row["current_import_id"],
            payload["model_version"],
            timestamp,
            Jsonb(payload),
        ),
    )


def current(
    db: Connection[Row],
    row: Row,
    directory: Path | None,
    model: LinearModel | None,
    timestamp: datetime,
) -> Row:
    stored = db.execute(
        "SELECT * FROM monitoring_snapshots WHERE campaign_id=%s AND owner_id=%s",
        (row["id"], row["owner_id"]),
    ).fetchone()
    if stored and stored["payload"].get("available"):
        payload = stored["payload"]
        try:
            digest = model_analytics.reference(directory, model, row["model_version"])["digest"]
        except (OSError, ValueError, KeyError, TypeError):
            digest = None
        if stored["model_version"] != row["model_version"] or digest != payload["reference_digest"]:
            return {
                **payload,
                "available": False,
                "features": [],
                "prediction": None,
                "reason": "Reference or model changed since scoring; no newer reference was substituted.",
                "measured_at": stored["measured_at"],
            }
        return {**payload, "measured_at": stored["measured_at"]}
    records = db.execute(
        """SELECT l.features,p.raw_score FROM predictions p JOIN leads l
           ON (l.id,l.campaign_id,l.owner_id)=(p.lead_id,p.campaign_id,p.owner_id)
           WHERE p.campaign_id=%s AND p.owner_id=%s ORDER BY p.rank LIMIT 50001""",
        (row["id"], row["owner_id"]),
    ).fetchall()
    source = db.execute(
        "SELECT quality FROM imports WHERE id=%s AND campaign_id=%s AND owner_id=%s",
        (row["current_import_id"], row["id"], row["owner_id"]),
    ).fetchone()
    payload = measure(
        directory,
        model,
        row["model_version"],
        [r["features"] for r in records],
        [r["raw_score"] for r in records],
        source["quality"] if source else None,
    )
    if row["current_import_id"] is not None:
        save(db, row, payload, timestamp)
    return {**payload, "measured_at": timestamp}
