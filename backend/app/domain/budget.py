from typing import Any

OUTCOMES = {"subscribed", "not_subscribed", "no_response", "call_failed", "not_contacted"}
FINAL_OUTCOMES = {"subscribed", "not_subscribed"}


class BudgetExceeded(ValueError):
    pass


def charge(outcome: str, cost_minor: int, charge_failed_calls: bool) -> int:
    if outcome not in OUTCOMES:
        raise ValueError("Unknown outcome.")
    return (
        0
        if outcome == "not_contacted" or (outcome == "call_failed" and not charge_failed_calls)
        else cost_minor
    )


def settlement(
    campaign: dict[str, Any], *, held_minor: int, old_charge: int, new_charge: int
) -> tuple[int, int, int, int]:
    reserved_delta = -held_minor
    spent_delta = new_charge - old_charge
    reserved = campaign["reserved_minor"] + reserved_delta
    spent = campaign["spent_minor"] + spent_delta
    if reserved < 0 or spent < 0 or reserved + spent > campaign["budget_minor"]:
        raise BudgetExceeded(
            "The correction would exceed the campaign budget. Release other uncalled holds or review the change.",
        )
    return reserved, spent, reserved_delta, spent_delta
