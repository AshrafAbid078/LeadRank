import pickle

import numpy as np
import pandas as pd
import pytest

from leadrank_training.backtesting import expanding_folds
from leadrank_training.baselines import fit_logistic, predict_logistic, predict_random
from leadrank_training.estimators import Candidate, fit_candidate


def test_expanding_folds_fit_only_on_the_earlier_prefix() -> None:
    training = pd.DataFrame({"row_ordinal": range(1, 101), "y": ["yes", "no"] * 50})
    folds = list(expanding_folds(training, [40, 55, 70, 85], 15))
    assert [(len(fit), len(evaluation)) for fit, evaluation in folds] == [
        (40, 15),
        (55, 15),
        (70, 15),
        (85, 15),
    ]
    assert all(
        fit["row_ordinal"].iloc[-1] + 1 == part["row_ordinal"].iloc[0] for fit, part in folds
    )
    with pytest.raises(ValueError, match="ordered backtest"):
        list(expanding_folds(training, [40, 50], 15))


def test_logistic_pipeline_reloads_and_handles_categories_unseen_during_fit() -> None:
    fields = ("pdays", "default", "month")
    frame = pd.DataFrame(
        {
            "pdays": [999, 0, 10, 999, 4, 8],
            "default": ["no", "no", "unknown", "unknown", "no", "no"],
            "month": ["may"] * 6,
            "y": ["no", "yes", "yes", "no", "no", "yes"],
        }
    )
    model = fit_logistic(frame, fields, {"C": 1.0, "solver": "lbfgs", "max_iter": 1000}, 1729)
    transformer = model.named_steps["preprocessing"]
    assert list(transformer.named_transformers_["category"].categories_[1]) == ["may"]
    assert transformer.named_transformers_["numeric"].named_steps["impute"].statistics_[0] == 6

    serving = pd.DataFrame(
        {
            "month": ["nov", "dec"],
            "default": ["unknown"] * 2,
            "pdays": [999] * 2,
            "duration": [0, 999],
            "y": ["no", "yes"],
        }
    )
    raw, probability = predict_logistic(model, serving, fields)
    replay = predict_logistic(
        pickle.loads(pickle.dumps(model)), serving.drop(columns=["y"]), fields
    )
    assert raw[0] == raw[1]
    assert np.array_equal(raw, replay[0])
    assert np.array_equal(probability, replay[1])
    assert list(transformer.named_transformers_["category"].categories_[1]) == ["may"]


def test_random_scores_and_reference_probabilities_are_separate() -> None:
    score, probability = predict_random(12, np.array([0, 0, 0, 1]), 1729)
    assert len(set(score)) == 12
    assert np.all(probability == 0.25)


def test_forest_runs_the_shared_pipeline_and_preserves_class_order() -> None:
    source = pd.DataFrame(
        {
            "pdays": [0, 4, 999, 7, 999, 2],
            "month": ["may", "may", "jul", "jul", "may", "jul"],
            "y": ["yes", "yes", "no", "yes", "no", "no"],
        }
    )
    candidate = Candidate("forest", "b", ("pdays", "month"), {"n_estimators": 4, "max_depth": 2}, 1)
    model = fit_candidate(candidate, source, seed=1729, threads=1)
    raw, probabilities = model.score_records([{"pdays": 999, "month": "nov"}])
    assert raw.shape == (1,)
    assert np.array_equal(raw, probabilities)
    assert 0 <= probabilities[0] <= 1
