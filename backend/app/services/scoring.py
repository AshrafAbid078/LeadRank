from math import isfinite
from typing import Any

from fastapi import HTTPException

from leadrank_model.pipeline import LinearModel
from leadrank_model.ranking import ranking_order


def compute(model: LinearModel, leads: list[dict[str, Any]]) -> list[tuple[Any, float, float, int]]:
    scores: list[float] = []
    probabilities: list[float] = []
    for start in range(0, len(leads), 1000):
        raw, mapped = model.score([row["features"] for row in leads[start : start + 1000]])
        if len(raw) != len(mapped) or len(raw) != len(leads[start : start + 1000]):
            raise HTTPException(503, "Model output does not match the input.")
        scores.extend(raw)
        probabilities.extend(mapped)
    if not all(isfinite(value) for value in scores) or not all(
        isfinite(value) and 0 <= value <= 1 for value in probabilities
    ):
        raise HTTPException(503, "Model output is unavailable. No ranking was saved.")
    order = ranking_order(scores, [row["customer_id"] for row in leads])
    return [
        (leads[index]["id"], scores[index], probabilities[index], rank)
        for rank, index in enumerate(order, 1)
    ]
