import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

METHODS = ("identity", "sigmoid", "isotonic")


def fit_calibrators(raw_scores: np.ndarray, outcomes: np.ndarray) -> dict:
    if raw_scores.shape != outcomes.shape or not np.isfinite(raw_scores).all():
        raise ValueError("Calibrator requires aligned finite scores.")
    if not np.array_equal(np.unique(outcomes), [0, 1]) or np.unique(raw_scores).size < 2:
        raise ValueError("Calibration requires both labels and varying scores.")
    sigmoid = LogisticRegression(C=1000.0, solver="lbfgs", max_iter=1000)
    sigmoid.fit(raw_scores.reshape(-1, 1), outcomes)
    isotonic = IsotonicRegression(out_of_bounds="clip")
    isotonic.fit(raw_scores, outcomes)
    return {"identity": None, "sigmoid": sigmoid, "isotonic": isotonic}


def calibrated_probability(
    method: str, calibrator: object, raw_scores: np.ndarray, base_probability: np.ndarray
) -> np.ndarray:
    if method == "identity":
        return base_probability
    if method == "sigmoid" and isinstance(calibrator, LogisticRegression):
        return calibrator.predict_proba(raw_scores.reshape(-1, 1))[:, 1]
    if method == "isotonic" and isinstance(calibrator, IsotonicRegression):
        return calibrator.predict(raw_scores)
    raise ValueError(f"Invalid calibrator for {method}.")
