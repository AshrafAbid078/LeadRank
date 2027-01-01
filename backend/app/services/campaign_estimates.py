"""Distinct effective-outcome populations for FR-19 and the owner's D08 choice."""

from datetime import datetime, timedelta
from decimal import Decimal, localcontext
from typing import Any

from psycopg import Connection

from app.domain.estimates import forecast
from app.domain.lifecycle import end_date, local_day

Row = dict[str, Any]


def metrics(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
    today = max(local_day(row, timestamp), row["start_date"])
    finish = end_date(row)
    if (
        today < finish
        and db.execute(
            "SELECT 1 FROM daily_lists WHERE campaign_id=%s AND owner_id=%s AND local_date=%s",
            (row["id"], row["owner_id"], today),
        ).fetchone()
    ):
        today += timedelta(days=1)
    records = db.execute(
        """WITH history AS (
             SELECT lead_id, bool_or(outcome='subscribed') AS positive,
                    bool_or(outcome='not_subscribed') AS negative
             FROM attempts WHERE campaign_id=%s AND owner_id=%s GROUP BY lead_id
           )
           SELECT p.probability,s.used_attempts,s.last_outcome,s.last_occurred_on,
                  s.outstanding_attempt_id,s.history_warning,
                  h.lead_id IS NOT NULL AS listed,coalesce(h.positive,false) AS positive,
                  coalesce(h.negative,false) AS negative
           FROM predictions p LEFT JOIN lead_call_state s
             ON (s.lead_id,s.campaign_id,s.owner_id)=(p.lead_id,p.campaign_id,p.owner_id)
           LEFT JOIN history h ON h.lead_id=p.lead_id
           WHERE p.campaign_id=%s AND p.owner_id=%s ORDER BY p.rank LIMIT 50001""",
        (row["id"], row["owner_id"], row["id"], row["owner_id"]),
    ).fetchall()
    counts = dict(
        eligible_customers=len(records),
        ever_listed_customers=0,
        observed_subscriptions=0,
        observed_negative_customers=0,
        pending_customers=0,
        released_uncontacted_customers=0,
        unlisted_customers=0,
        exhausted_or_blocked_unlabeled_customers=0,
        conflicting_final_customers=0,
        history_warning_customers=0,
        final_customers_with_holds=0,
    )
    expected = Decimal(0)
    unlisted = []
    free = row["budget_minor"] - row["reserved_minor"] - row["spent_minor"]
    with localcontext() as context:
        context.prec = 60
        for item in records:
            counts["ever_listed_customers"] += int(item["listed"])
            counts["history_warning_customers"] += int(bool(item["history_warning"]))
            final = item["positive"] or item["negative"]
            counts["conflicting_final_customers"] += int(item["positive"] and item["negative"])
            counts["final_customers_with_holds"] += int(
                final and item["outstanding_attempt_id"] is not None
            )
            if item["positive"]:
                counts["observed_subscriptions"] += 1
            elif item["negative"]:
                counts["observed_negative_customers"] += 1
            elif not item["listed"]:
                counts["unlisted_customers"] += 1
                unlisted.append(item["probability"])
            elif not item["used_attempts"] and item["outstanding_attempt_id"] is None:
                counts["released_uncontacted_customers"] += 1
            else:
                retry = (
                    row["state"] in {"Active", "Paused"}
                    and today < finish
                    and free >= row["cost_per_call_minor"]
                    and (item["used_attempts"] or 0) < row["max_attempts"]
                    and item["last_outcome"] in {"no_response", "call_failed"}
                    and item["last_occurred_on"] is not None
                    and (finish - item["last_occurred_on"]).days > row["retry_interval_days"]
                )
                if item["outstanding_attempt_id"] is not None or retry:
                    counts["pending_customers"] += 1
                    expected += Decimal(str(item["probability"]))
                else:
                    counts["exhausted_or_blocked_unlabeled_customers"] += 1
    return {
        **counts,
        "expected_pending_subscriptions": str(expected),
        "model_version": row["model_version"],
        "as_of": timestamp,
        "campaign_state": row["state"],
        "unlisted_forecast": forecast(
            unlisted,
            {
                "budget_minor": free,
                "cost_per_call_minor": row["cost_per_call_minor"],
                "daily_capacity": row["daily_capacity"],
                "duration_days": max(0, (finish - today).days)
                if row["state"] in {"Scored", "Active", "Paused"}
                else 0,
                "value_per_subscription_minor": row["value_per_subscription_minor"],
            },
        ),
        "assumptions": [
            "Scenario estimate: original calibrated probabilities, once per unresolved listed customer.",
            "Pending means a hold or an individually feasible retry; shared future capacity is not allocated.",
            "Any effective Subscribed outcome counts once, including a contradictory final history.",
            "Released uncontacted and exhausted or blocked unlabeled customers add no pending probability.",
            "Unlisted forecast uses free money and future ungenerated days, assuming no competing retries or released customers. It is a separate upper bound, not additive to pending reach.",
        ],
    }
