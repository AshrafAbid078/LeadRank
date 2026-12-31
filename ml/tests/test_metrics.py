import numpy as np
import pytest

from leadrank_training.baselines import random_permutation_summary
from leadrank_training.metrics import Evaluation, evaluate
from leadrank_training.uncertainty import paired_difference

CONFIG = Evaluation(1000, [500, 2000], [50, 100, 200], 100, 0.5, 10, 100, 300)


def test_hand_calculation_ranks_within_each_batch_and_keeps_tail_separate() -> None:
    labels = np.array([1] * 20 + [0] * 80 + [1] * 60 + [0] * 840 + [1] * 3)
    scores = np.r_[-np.arange(1000), [4, 5, 6]]
    result = evaluate(
        labels, scores, np.full(len(labels), 0.08), np.arange(1, 1004), CONFIG, seed=1729
    )
    report = result["batches"]["1000"]
    group = report["complete"][0]
    assert group["precision_at_100"] == pytest.approx(0.20)
    assert group["recall_at_100"] == pytest.approx(0.25)
    assert group["lift_at_100"] == pytest.approx(2.5)
    assert report["tail"]["rows"] == 3 and report["tail"]["precision_at_100"] is None
    assert report["macro"]["precision_at_100"]["groups"] == 1
    assert result["whole_partition"]["precision_at_100"] == pytest.approx(0.23)
    assert result["primary_summary"]["ci95"] == pytest.approx([0.20, 0.20])
    assert set(result["batches"]) == {"500", "1000", "2000"}


def test_zero_positive_and_probability_boundary_cases() -> None:
    n = 1000
    data = np.zeros(n)
    result = evaluate(data, data, data, np.arange(1, n + 1), CONFIG, seed=1729)
    report = result["whole_partition"]
    assert report["precision_at_100"] == 0
    assert report["recall_at_100"] is None and report["lift_at_100"] is None
    assert report["roc_auc"] is None and report["average_precision"] is None
    assert report["f1"] is None and report["brier"] == 0
    assert report["calibration"][0]["rows"] == n
    assert report["calibration"][-1]["rows"] == 0
    out = evaluate(
        np.array([0, 1]), np.array([0, 1]), np.array([0, 1]), np.arange(1, 3), CONFIG, seed=1729
    )
    assert out["whole_partition"]["calibration"][-1]["mean_probability"] == 1.0
    assert out["whole_partition"]["roc_auc"] == 1.0
    with pytest.raises(ValueError, match="chronological"):
        evaluate(
            np.array([0, 1]),
            np.array([0, 1]),
            np.array([0, 1]),
            np.array([2, 1]),
            CONFIG,
            seed=1729,
        )


def test_random_replay_and_paired_resampling() -> None:
    outcomes = np.array([0, 1] * 1000)
    options = {"batch_size": 1000, "k": 100, "repetitions": 100, "seed": 1729}
    result = random_permutation_summary(outcomes, **options)
    assert result == random_permutation_summary(outcomes, **options)
    assert result["expected_macro"] == 0.5
    pair = paired_difference([0.25, 0.40], [0.05, 0.20], seed=1729, draws=100)
    assert pair["ci95"] == pytest.approx([0.20, 0.20])
    with pytest.raises(ValueError, match="same groups"):
        paired_difference([0.25], [0.05, 0.20], seed=1729, draws=100)
