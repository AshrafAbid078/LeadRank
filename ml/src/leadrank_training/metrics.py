from dataclasses import dataclass

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from leadrank_model.ranking import ranking_order

from .uncertainty import bootstrap_mean


@dataclass(frozen=True)
class Evaluation:
    primary_batch_size: int
    robustness_batch_sizes: list[int]
    precision_k: list[int]
    primary_k: int
    f1_threshold: float
    calibration_bins: int
    random_repetitions: int
    bootstrap_draws: int

    def __post_init__(self) -> None:
        if (
            not self.precision_k
            or len(self.precision_k) != len(set(self.precision_k))
            or self.primary_k not in self.precision_k
            or not 0 <= self.f1_threshold <= 1
            or min(
                self.primary_batch_size,
                *self.robustness_batch_sizes,
                *self.precision_k,
                self.calibration_bins,
                self.random_repetitions,
                self.bootstrap_draws,
            )
            <= 0
        ):
            raise ValueError("Invalid evaluation configuration.")


def ranking_group(
    labels: np.ndarray,
    scores: np.ndarray,
    ordinals: np.ndarray,
    config: Evaluation,
) -> dict:
    ids = [f"{ordinal:012}" for ordinal in ordinals]
    ordered = labels[ranking_order(scores.tolist(), ids)]
    n = len(labels)
    positives = int(labels.sum())
    prevalence = positives / n
    precision = {k: float(ordered[:k].mean()) if n >= k else None for k in config.precision_k}
    top_k = config.primary_k
    hits = int(ordered[:top_k].sum()) if n >= top_k else None
    return {
        "first_ordinal": int(ordinals[0]),
        "last_ordinal": int(ordinals[-1]),
        "rows": n,
        "positives": positives,
        "prevalence": prevalence,
        **{f"precision_at_{k}": result for k, result in precision.items()},
        f"recall_at_{top_k}": hits / positives if hits is not None and positives else None,
        f"lift_at_{top_k}": precision[top_k] / prevalence
        if hits is not None and positives
        else None,
    }


def probability_metrics(
    labels: np.ndarray, scores: np.ndarray, probabilities: np.ndarray, config: Evaluation
) -> dict:
    decision = probabilities >= config.f1_threshold
    true_positives = int((decision & (labels == 1)).sum())
    denominator = int(decision.sum()) + int(labels.sum())
    clipped = np.clip(probabilities, 1e-15, 1 - 1e-15)
    both_classes = len(np.unique(labels)) == 2
    edges = np.linspace(0, 1, config.calibration_bins + 1)
    bins = np.searchsorted(edges[1:-1], probabilities, side="right")
    curve = []
    for i in range(config.calibration_bins):
        mask = bins == i
        count = int(mask.sum())
        curve.append(
            {
                "lower": float(edges[i]),
                "upper": float(edges[i + 1]),
                "rows": count,
                "mean_probability": float(probabilities[mask].mean()) if count else None,
                "observed_rate": float(labels[mask].mean()) if count else None,
            }
        )
    return {
        "average_precision": float(average_precision_score(labels, scores))
        if both_classes
        else None,
        "roc_auc": float(roc_auc_score(labels, scores)) if both_classes else None,
        "f1": 2 * true_positives / denominator if denominator else None,
        "brier": float(np.mean((probabilities - labels) ** 2)),
        "log_loss": float(-np.mean(labels * np.log(clipped) + (1 - labels) * np.log1p(-clipped))),
        "calibration": curve,
    }


def evaluate(
    labels: np.ndarray,
    scores: np.ndarray,
    probabilities: np.ndarray,
    ordinals: np.ndarray,
    config: Evaluation,
    *,
    seed: int,
) -> dict:
    n = len(labels)
    if not n or any(data.shape != (n,) for data in (labels, scores, probabilities, ordinals)):
        raise ValueError("Evaluation inputs must be nonempty, aligned vectors.")
    if (
        not np.isin(labels, [0, 1]).all()
        or not np.isfinite(scores).all()
        or not np.isfinite(probabilities).all()
        or ((probabilities < 0) | (probabilities > 1)).any()
        or not np.issubdtype(ordinals.dtype, np.integer)
        or (np.diff(ordinals) != 1).any()
    ):
        raise ValueError("Invalid labels, scores, probabilities or chronological ordinals.")

    groups = {}
    for size in (config.primary_batch_size, *config.robustness_batch_sizes):
        end = n - n % size
        batches = [
            ranking_group(
                labels[start : start + size],
                scores[start : start + size],
                ordinals[start : start + size],
                config,
            )
            for start in range(0, end, size)
        ]
        names = [
            *(f"precision_at_{k}" for k in config.precision_k),
            f"recall_at_{config.primary_k}",
            f"lift_at_{config.primary_k}",
        ]
        macro = {}
        for name in names:
            values = [batch[name] for batch in batches if batch[name] is not None]
            macro[name] = {
                "mean": float(np.mean(values)) if values else None,
                "groups": len(values),
                "excluded_groups": len(batches) - len(values),
            }
        groups[str(size)] = {
            "complete": batches,
            "macro": macro,
            "tail": ranking_group(labels[end:], scores[end:], ordinals[end:], config)
            if end < n
            else None,
        }
    primary = groups[str(config.primary_batch_size)]["complete"]
    primary_values = [
        group[f"precision_at_{config.primary_k}"]
        for group in primary
        if group[f"precision_at_{config.primary_k}"] is not None
    ]
    return {
        "batches": groups,
        "primary_summary": bootstrap_mean(primary_values, seed=seed, draws=config.bootstrap_draws),
        "whole_partition": {
            **ranking_group(labels, scores, ordinals, config),
            **probability_metrics(labels, scores, probabilities, config),
        },
    }
