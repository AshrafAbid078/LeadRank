"""Version-one aggregate bins shared by offline reference preparation and serving."""

from bisect import bisect_right
from collections import Counter
from math import isfinite
from typing import Any

from .schema import CATEGORICAL_DOMAINS


def histogram(values: list[Any], field: str, edges: list[float] | None = None) -> dict[str, int]:
    if field in CATEGORICAL_DOMAINS:
        result = dict.fromkeys((*CATEGORICAL_DOMAINS[field], "__missing__", "__unseen__"), 0)
        for value in values:
            text = "" if value is None else str(value).strip().lower()
            key = "__missing__" if not text else text if text in result else "__unseen__"
            result[key] += 1
        return result
    boundaries = sorted(set(edges or []))
    if any(not isfinite(value) for value in boundaries):
        raise ValueError("Nonfinite boundaries.")
    counts: Counter[str] = Counter({f"bin_{i}": 0 for i in range(len(boundaries) + 1)})
    counts["__missing__"] = 0
    if field == "pdays":
        counts["__never_contacted__"] = 0
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            number = float("nan")
        if not isfinite(number):
            key = "__missing__"
        elif field == "pdays" and number == 999:
            key = "__never_contacted__"
        else:
            key = f"bin_{bisect_right(boundaries, number)}"
        counts[key] += 1
    return dict(counts)


def variation(current: dict[str, int], baseline: dict[str, int]) -> float | None:
    a, b = sum(current.values()), sum(baseline.values())
    if not a or not b:
        return None
    return 0.5 * sum(
        abs(current.get(key, 0) / a - baseline.get(key, 0) / b)
        for key in set(current) | set(baseline)
    )


def labeled_rates(positive: int, negative: int, listed: int) -> dict[str, Any]:
    final = positive + negative
    return {
        "subscribed": positive,
        "not_subscribed": negative,
        "final_customers": final,
        "listed_customers": listed,
        "coverage": final / listed if listed else None,
        "observed_conversion": positive / final if final else None,
        "coverage_reason": None if listed else "No listed customers.",
        "conversion_reason": None if final else "No final outcomes.",
    }
