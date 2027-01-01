"""Consistent aggregate reporting over effective outcomes and pinned rankings."""

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg import Connection
from psycopg.types.json import Jsonb

from app.api.dependencies import connection
from app.config import Settings
from app.domain.estimates import forecast
from app.services import calling, campaign_estimates, campaigns, idempotency, monitoring, scenarios
from app.services.retention import VISIBLE
from leadrank_model.monitoring import labeled_rates
from leadrank_model.pipeline import LinearModel

Row = dict[str, Any]


def build(
    db: Connection[Row],
    row: Row,
    settings: Settings,
    model: LinearModel | None,
    timestamp: datetime,
) -> Row:
    if row["model_version"] is None:
        raise HTTPException(409, "Score a campaign before opening analytics.")
    population = campaign_estimates.metrics(db, row, timestamp)
    source = db.execute(
        "SELECT counts FROM imports WHERE id=%s AND campaign_id=%s AND owner_id=%s",
        (row["current_import_id"], row["id"], row["owner_id"]),
    ).fetchone()
    inputs = {
        name: row[name]
        for name in (
            "budget_minor",
            "cost_per_call_minor",
            "daily_capacity",
            "duration_days",
            "value_per_subscription_minor",
        )
    }
    return calling.wire(
        {
            "report_schema": "leadrank-report-v1",
            "as_of": timestamp,
            "campaign_id": row["id"],
            "campaign_revision": row["revision"],
            "model_version": row["model_version"],
            "campaign_state": row["state"],
            "cohort": "All distinct eligible customers in this campaign; effective assignment outcomes at snapshot time.",
            "balances": {
                name: str(value)
                for name, value in {
                    "budget_minor": row["budget_minor"],
                    "reserved_minor": row["reserved_minor"],
                    "spent_minor": row["spent_minor"],
                    "remaining_minor": row["budget_minor"]
                    - row["reserved_minor"]
                    - row["spent_minor"],
                }.items()
            },
            "population": population,
            "rates": labeled_rates(
                population["observed_subscriptions"],
                population["observed_negative_customers"],
                population["ever_listed_customers"],
            ),
            "forecast": {
                "inputs": inputs,
                "results": forecast(scenarios.probabilities(db, row), inputs),
                "assumptions": scenarios.ASSUMPTIONS,
            },
            "import_counts": source["counts"] if source else None,
            "monitoring": monitoring.current(db, row, settings.model_directory, model, timestamp),
            "interpretation": [
                "Outcome rates are conditional on selected customers and observed final outcomes, not causal conversion lift.",
                "Any effective Subscribed counts once; conflicting final histories remain warnings and are not training labels.",
                "No-response, failed and released calls are not negative labels.",
                "All forecast financial totals are scenario estimates; balances are actual ledger counters.",
            ],
        }
    )


def save(
    db: Connection[Row],
    row: Row,
    settings: Settings,
    model: LinearModel | None,
    key: str,
    timestamp: datetime,
) -> Row:
    operation = str(row["id"]) + ":report"
    prior = idempotency.lookup(db, row["owner_id"], operation, key, {}, timestamp)
    if prior is not None:
        return get(db, row["owner_id"], row["id"], UUID(prior["id"]))
    identity = uuid4()
    payload = {**build(db, row, settings, model, timestamp), "report_id": str(identity)}
    db.execute(
        "INSERT INTO report_snapshots(id,campaign_id,owner_id,created_at,payload) VALUES (%s,%s,%s,%s,%s)",
        (identity, row["id"], row["owner_id"], timestamp, Jsonb(payload)),
    )
    idempotency.save(db, row["owner_id"], operation, key, {}, {"id": str(identity)}, timestamp)
    campaigns.audit(db, row["owner_id"], "report_created", row["id"], timestamp)
    return payload


def get(db: Connection[Row], owner: UUID, campaign: UUID, identity: UUID) -> Row:
    campaigns.get(db, owner, campaign)
    stored = db.execute(
        "SELECT payload FROM report_snapshots WHERE id=%s AND campaign_id=%s AND owner_id=%s",
        (identity, campaign, owner),
    ).fetchone()
    if stored is None:
        raise HTTPException(404, "Report is unavailable.")
    return stored["payload"]


def dashboard(
    settings: Settings, owner: UUID, timestamp: datetime, start: date | None, finish: date | None
) -> Row:
    if start and finish and start > finish:
        raise HTTPException(422, "Start date must not follow end date.")
    if finish == date.max:
        raise HTTPException(422, "Choose an end date before the maximum calendar date.")
    clause = "owner_id=%s AND (%s::date IS NULL OR created_at>=%s::date::timestamptz) AND (%s::date IS NULL OR created_at<%s::date::timestamptz)"
    clause += " AND (" + VISIBLE + ")"
    args = (owner, start, start, finish, finish + timedelta(days=1) if finish else None, timestamp)
    with connection(settings) as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        db.execute("SET LOCAL TIME ZONE 'UTC'")
        totals = db.execute(
            f"""WITH selected AS (SELECT * FROM campaigns WHERE {clause})
                SELECT count(*) AS campaigns,coalesce(sum(budget_minor),0) AS budget_minor,
                coalesce(sum(reserved_minor),0) AS reserved_minor,coalesce(sum(spent_minor),0) AS spent_minor,
                coalesce(sum(budget_minor-reserved_minor-spent_minor),0) AS remaining_minor
                FROM selected""",
            args,
        ).fetchone()
        states = db.execute(
            f"""SELECT CASE WHEN state IN ('Active','Paused') AND
                  (start_date+duration_days)<=timezone(time_zone,%s::timestamptz)::date THEN 'Completed' ELSE state END AS state,
                  count(*) AS count FROM campaigns WHERE {clause} GROUP BY 1 ORDER BY 1""",
            (timestamp, *args),
        ).fetchall()
        outcomes = db.execute(
            f"""WITH selected AS (SELECT id FROM campaigns WHERE {clause}),
                 customers AS (SELECT a.campaign_id,a.lead_id,bool_or(a.outcome='subscribed') AS positive,
                               bool_or(a.outcome='not_subscribed') AS negative,
                               bool_or(a.status='pending') AS held
                          FROM attempts a JOIN selected c ON c.id=a.campaign_id WHERE a.owner_id=%s GROUP BY a.campaign_id,a.lead_id)
                SELECT count(*) AS listed,count(*) FILTER(WHERE positive) AS positive,
                       count(*) FILTER(WHERE negative AND NOT coalesce(positive,false)) AS negative,
                       count(*) FILTER(WHERE positive AND negative) AS conflicts,
                       count(*) FILTER(WHERE held) AS holds FROM customers""",
            (*args, owner),
        ).fetchone()
        recent = db.execute(
            f"SELECT id,name,CASE WHEN state IN ('Active','Paused') AND (start_date+duration_days)<=timezone(time_zone,%s::timestamptz)::date THEN 'Completed' ELSE state END AS state,model_version,updated_at FROM campaigns WHERE {clause} ORDER BY updated_at DESC,id DESC LIMIT 10",
            (timestamp, *args),
        ).fetchall()
    assert totals is not None and outcomes is not None
    return calling.wire(
        {
            "as_of": timestamp,
            "demo": False,
            "cohort": "Owned campaigns created in the selected UTC date interval. Customers count once per campaign, not across campaigns.",
            "date_from": start,
            "date_to": finish,
            "campaigns": totals["campaigns"],
            "states": states,
            "balances": {
                key: str(totals[key])
                for key in ("budget_minor", "reserved_minor", "spent_minor", "remaining_minor")
            },
            "rates": labeled_rates(outcomes["positive"], outcomes["negative"], outcomes["listed"]),
            "conflicting_final_customers": outcomes["conflicts"],
            "held_customers": outcomes["holds"],
            "recent_campaigns": recent,
        }
    )
