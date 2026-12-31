import numpy as np
import pytest

from leadrank_model.ranking import ranking_order
from leadrank_training.calibration import calibrated_probability, fit_calibrators
from leadrank_training.selection import choose_mapping


def test_calibration_clips_outside_range_and_is_separate_from_ranking() -> None:
    train_scores = np.array([-2.0, -1.0, 0.0, 1.0, 2.0, 3.0])
    methods = fit_calibrators(train_scores, np.array([0, 0, 0, 1, 1, 1]))
    raw = np.array([7.0, 8.0, -7.0])
    base = np.array([0.9, 0.99, 0.01])
    isotonic = calibrated_probability("isotonic", methods["isotonic"], raw, base)
    assert np.array_equal(isotonic, [1.0, 1.0, 0.0])
    assert ranking_order(raw.tolist(), ["A", "B", "C"]) == [1, 0, 2]
    assert np.array_equal(calibrated_probability("identity", None, raw, base), base)
    with pytest.raises(ValueError, match="both labels"):
        fit_calibrators(train_scores, np.ones(len(train_scores)))


def test_calibration_choice_uses_loss_then_brier_then_predeclared_order() -> None:
    metrics = {
        "identity": {"log_loss": 0.21, "brier": 0.10},
        "sigmoid": {"log_loss": 0.20, "brier": 0.12},
        "isotonic": {"log_loss": 0.20, "brier": 0.11},
    }
    assert choose_mapping(metrics) == "isotonic"
    metrics["isotonic"] = dict(metrics["sigmoid"])
    assert choose_mapping(metrics) == "sigmoid"
