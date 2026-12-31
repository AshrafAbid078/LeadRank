from dataclasses import asdict
from time import perf_counter

import numpy as np
import pandas as pd

from .baselines import labels
from .estimators import Candidate, fit_candidate
from .metrics import Evaluation, ranking_group
from .source import ORDINAL
from .tracking import peak_rss_bytes


def describe(candidate: Candidate) -> dict:
    return {**asdict(candidate), "name": candidate.name}


def backtest(
    candidate: Candidate,
    folds: list[tuple[pd.DataFrame, pd.DataFrame]],
    config: Evaluation,
    *,
    seed: int,
    threads: int,
    ledger: list[dict],
) -> dict:
    trial = {"candidate": describe(candidate), "seed": seed, "fits": []}
    started = perf_counter()
    ledger.append(trial)
    try:
        for train, check in folds:
            fitted = fit_candidate(candidate, train, seed=seed, threads=threads)
            raw, _ = fitted.score(check)
            y = labels(check)
            ids = check[ORDINAL].to_numpy()
            size = config.primary_batch_size
            groups = [
                ranking_group(
                    y[start : start + size],
                    raw[start : start + size],
                    ids[start : start + size],
                    config,
                )
                for start in range(0, len(y) - size + 1, size)
            ]
            precision = [group[f"precision_at_{config.primary_k}"] for group in groups]
            trial["fits"].append(
                {
                    "fit_last_ordinal": int(train[ORDINAL].iloc[-1]),
                    "eval_first_ordinal": int(ids[0]),
                    "eval_last_ordinal": int(ids[-1]),
                    "group_precision": precision,
                    "tail_rows": len(y) % size,
                    "mean_precision": float(np.mean(precision)),
                }
            )
        trial["mean_precision"] = float(np.mean([fold["mean_precision"] for fold in trial["fits"]]))
        trial["status"] = "completed"
    except Exception as exc:
        trial.update(status="failed", exception_type=type(exc).__name__, diagnostic=str(exc)[:500])
    finally:
        trial["elapsed_seconds"] = round(perf_counter() - started, 6)
        trial["peak_rss_bytes"] = peak_rss_bytes()
    return trial
