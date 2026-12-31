from collections.abc import Iterator

import pandas as pd

from .source import ORDINAL


def expanding_folds(
    training: pd.DataFrame,
    fit_end_percentages: list[int],
    evaluation_percent: int,
) -> Iterator[tuple[pd.DataFrame, pd.DataFrame]]:
    if (
        not fit_end_percentages
        or sorted(set(fit_end_percentages)) != fit_end_percentages
        or evaluation_percent < 1
        or fit_end_percentages[0] < 1
        or fit_end_percentages[-1] + evaluation_percent > 100
        or any(
            right - left < evaluation_percent
            for left, right in zip(fit_end_percentages, fit_end_percentages[1:], strict=False)
        )
        or not training[ORDINAL].diff().iloc[1:].eq(1).all()
    ):
        raise ValueError("Invalid ordered backtest configuration.")
    for percentage in fit_end_percentages:
        cut = len(training) * percentage // 100
        end = len(training) * (percentage + evaluation_percent) // 100
        fit, evaluation = training.iloc[:cut], training.iloc[cut:end]
        if fit["y"].nunique() != 2 or evaluation["y"].nunique() != 2:
            raise ValueError("Both classes are required in each backtest slice.")
        yield fit, evaluation
