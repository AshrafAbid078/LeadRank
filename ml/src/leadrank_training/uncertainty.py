from collections.abc import Sequence

import numpy as np


def bootstrap_mean(values: Sequence[float], *, seed: int, draws: int) -> dict | None:
    if len(values) == 0:
        return None
    if draws < 1:
        raise ValueError("Bootstrap needs at least one draw.")
    data = np.asarray(values, dtype=float)
    if data.ndim != 1 or not np.isfinite(data).all():
        raise ValueError("Bootstrap inputs must be finite and one-dimensional.")
    indices = np.random.default_rng(seed).integers(0, len(data), size=(draws, len(data)))
    low, high = np.percentile(data[indices].mean(axis=1), [2.5, 97.5])
    return {
        "mean": float(data.mean()),
        "min": float(data.min()),
        "max": float(data.max()),
        "ci95": [float(low), float(high)],
        "groups": len(data),
    }


def paired_difference(
    values: Sequence[float], baseline: Sequence[float], *, seed: int, draws: int
) -> dict | None:
    if len(values) != len(baseline):
        raise ValueError("Paired comparisons require the same groups.")
    return bootstrap_mean(
        [left - right for left, right in zip(values, baseline, strict=True)],
        seed=seed,
        draws=draws,
    )
