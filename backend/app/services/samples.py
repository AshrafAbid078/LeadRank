from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from app.services.csv_io import csv_record
from app.services.imports import schema_id
from app.services.scoring import compute
from leadrank_model.pipeline import LinearModel

DEMO_ID = UUID("00000000-0000-4000-8000-000000000006")


def rows(model: LinearModel, count: int = 20) -> list[dict[str, Any]]:
    result = []
    for index in range(count):
        previous = index % 3
        template = {
            "age": 30 + index,
            "marital": "single",
            "job": "services",
            "education": "high.school",
            "default": "no",
            "housing": "yes",
            "loan": "no",
            "pdays": 999 if previous == 0 else 7,
            "previous": previous,
            "poutcome": "nonexistent" if previous == 0 else "success",
        }
        result.append(
            {
                "id": UUID(int=index + 1),
                "customer_id": f"SAMPLE_{index + 1:04d}",
                "features": {field: template[field] for field in model.fields},
            }
        )
    return result


def csv_sample(model: LinearModel) -> str:
    header = ["customer_id", *model.fields, "do_not_contact"]
    return csv_record(header) + "".join(
        csv_record(
            [row["customer_id"], *[row["features"][field] for field in model.fields], "false"]
        )
        for row in rows(model)
    )


def campaign(model: LinearModel, timestamp: datetime) -> dict[str, Any]:
    start = timestamp.date()
    return dict(
        id=DEMO_ID,
        name="Sample campaign",
        state="Scored",
        revision=0,
        budget_minor=100_000,
        cost_per_call_minor=2_000,
        daily_capacity=10,
        start_date=start,
        duration_days=7,
        end_date_exclusive=(start + timedelta(days=7)).isoformat(),
        time_zone="Asia/Dhaka",
        value_per_subscription_minor=10_000,
        charge_failed_calls=True,
        retry_interval_days=2,
        max_attempts=3,
        reserved_minor=0,
        spent_minor=0,
        remaining_minor=100_000,
        model_version=model.version,
        scored_at=timestamp,
        created_at=timestamp,
        updated_at=timestamp,
        current_import_id=None,
        demo=True,
        allowed_actions=["ranking"],
        import_preview={
            "counts": {"total": 20, "eligible": 20, "duplicate": 0, "invalid": 0, "restricted": 0},
            "schema_id": schema_id(model),
            "accepted": True,
        },
    )


def ranking(model: LinearModel) -> list[dict[str, Any]]:
    leads = rows(model)
    identities = {row["id"]: row["customer_id"] for row in leads}
    return [
        {
            "lead_id": identity,
            "customer_id": identities[identity],
            "raw_score": raw,
            "probability": probability,
            "rank": rank,
            "model_version": model.version,
        }
        for identity, raw, probability, rank in compute(model, leads)
    ]
