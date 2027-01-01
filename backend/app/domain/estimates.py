"""Pure unique-customer scenario arithmetic; money is integer paisa."""

from decimal import ROUND_HALF_UP, Decimal, localcontext
from math import isfinite
from typing import Any


def forecast(probabilities: list[float], inputs: dict[str, int]) -> dict[str, Any]:
    if any(not isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError("Invalid probability.")
    count = min(
        len(probabilities),
        inputs["budget_minor"] // inputs["cost_per_call_minor"],
        inputs["daily_capacity"] * inputs["duration_days"],
    )
    with localcontext() as context:
        context.prec = 60
        expected = sum((Decimal(str(p)) for p in probabilities[:count]), Decimal(0))
        cost = count * inputs["cost_per_call_minor"]
        gross = expected * inputs["value_per_subscription_minor"]
        # Strings preserve aggregate amounts above JavaScript's safe integer boundary.
        return {
            "eligible_customers": len(probabilities),
            "reachable_customers": count,
            "expected_subscriptions": str(expected),
            "calling_cost_minor": str(cost),
            "gross_value_minor": str(gross.quantize(Decimal(1), rounding=ROUND_HALF_UP)),
            "net_value_minor": str((gross - cost).quantize(Decimal(1), rounding=ROUND_HALF_UP)),
            "unused_budget_minor": str(inputs["budget_minor"] - cost),
        }
