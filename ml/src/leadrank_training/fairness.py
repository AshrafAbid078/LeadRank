import numpy as np
import pandas as pd

from leadrank_model.ranking import ranking_order

from .baselines import labels
from .source import ORDINAL


def group_review(
    frame: pd.DataFrame,
    scores: np.ndarray,
    probabilities: np.ndarray,
    *,
    batch_size: int,
    k: int,
) -> dict:
    size = len(frame) // batch_size * batch_size
    rows = frame.iloc[:size]
    actual = labels(rows)
    probabilities = probabilities[:size]
    selected = np.zeros(size, dtype=bool)
    for start in range(0, size, batch_size):
        group = rows.iloc[start : start + batch_size]
        ids = [f"{value:012}" for value in group[ORDINAL]]
        top = ranking_order(scores[start : start + batch_size].tolist(), ids)[:k]
        selected[np.asarray(top) + start] = True

    ages = pd.cut(
        pd.to_numeric(rows["age"]),
        [0, 30, 45, 60, np.inf],
        right=False,
        labels=["Under 30", "30–44", "45–59", "60+"],
    )
    by_group = {}
    for field, values in (("age", ages), ("marital", rows["marital"])):
        summary = {}
        for key in values.unique():
            mask = values.eq(key).to_numpy(dtype=bool)
            count = int(mask.sum())
            if count < 30:
                summary[str(key)] = {"status": "insufficient_support"}
                continue
            top = mask & selected
            true_top = int(actual[top].sum())
            positives = int(actual[mask].sum())
            batch_rates = []
            for start in range(0, size, batch_size):
                part = slice(start, start + batch_size)
                if mask[part].sum() >= 30:
                    batch_rates.append(float(top[part].sum() / mask[part].sum()))
            summary[str(key)] = {
                "status": "reported",
                "support_at_least_30": True,
                "representation": round(count / size, 4),
                "selection_rate": round(float(top.sum() / count), 4),
                "selection_gap": round(float(top.sum() / count - selected.mean()), 4),
                "selection_rate_range": [round(min(batch_rates), 4), round(max(batch_rates), 4)]
                if batch_rates
                else None,
                "precision": round(true_top / int(top.sum()), 4) if top.sum() >= 30 else None,
                "recall": round(true_top / positives, 4) if positives >= 10 else None,
                "observed_rate": round(float(actual[mask].mean()), 4),
                "mean_probability": round(float(probabilities[mask].mean()), 4),
                "brier": round(float(np.mean((probabilities[mask] - actual[mask]) ** 2)), 5),
            }
        by_group[field] = summary
    return {"rows": size, "selection_rate": float(selected.mean()), "groups": by_group}
