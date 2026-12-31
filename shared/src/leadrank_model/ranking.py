from collections.abc import Sequence
from math import isfinite


def ranking_order(scores: Sequence[float], customer_ids: Sequence[str]) -> list[int]:
    if len(scores) != len(customer_ids) or len(set(customer_ids)) != len(scores):
        raise ValueError("Scores require one distinct customer ID per row.")
    if not all(isfinite(score) for score in scores):
        raise ValueError("Ranking scores must be finite.")
    return sorted(
        range(len(scores)),
        key=lambda index: (-scores[index], customer_ids[index].encode("utf-8")),
    )
