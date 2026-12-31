import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from leadrank_model.features import prepare_inputs
from leadrank_model.schema import validate_fields

from .preprocessing import preprocessor


def labels(frame: pd.DataFrame) -> np.ndarray:
    if not frame["y"].isin(["yes", "no"]).all():
        raise ValueError("Unexpected target value.")
    return frame["y"].eq("yes").to_numpy(dtype=np.int8)


def records(frame: pd.DataFrame, fields: tuple[str, ...]) -> list[dict]:
    validate_fields(fields)
    return frame.loc[:, list(fields)].to_dict(orient="records")


def fit_logistic(
    frame: pd.DataFrame, fields: tuple[str, ...], options: dict, seed: int
) -> Pipeline:
    pipeline = Pipeline(
        [
            ("input", FunctionTransformer(prepare_inputs, kw_args={"fields": fields})),
            ("preprocessing", preprocessor(fields)),
            ("model", LogisticRegression(random_state=seed, **options)),
        ]
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        pipeline.fit(records(frame, fields), labels(frame))
    return pipeline


def predict_logistic(
    pipeline: Pipeline, frame: pd.DataFrame, fields: tuple[str, ...]
) -> tuple[np.ndarray, np.ndarray]:
    inputs = records(frame, fields)
    classes = pipeline.named_steps["model"].classes_
    if not np.array_equal(classes, [0, 1]):
        raise ValueError("Logistic baseline requires binary classes 0 and 1.")
    return pipeline.decision_function(inputs), pipeline.predict_proba(inputs)[:, 1]


def predict_random(n: int, training_labels: np.ndarray, seed: int) -> tuple[np.ndarray, np.ndarray]:
    scores = np.random.default_rng(seed).permutation(n).astype(float)
    return scores, np.full(n, training_labels.mean())


def random_permutation_summary(
    outcomes: np.ndarray, *, batch_size: int, k: int, repetitions: int, seed: int
) -> dict | None:
    groups = len(outcomes) // batch_size
    if groups == 0 or k > batch_size:
        return None
    rng = np.random.default_rng(seed)
    samples = []
    expected = []
    for index in range(groups):
        batch = outcomes[index * batch_size : (index + 1) * batch_size]
        expected.append(float(batch.mean()))
        samples.append(
            np.fromiter(
                (rng.permutation(batch)[:k].mean() for _ in range(repetitions)),
                dtype=float,
                count=repetitions,
            )
        )
    repeated_macro = np.mean(samples, axis=0)
    low, high = np.percentile(repeated_macro, [2.5, 97.5])
    return {
        "expected_by_group": expected,
        "expected_macro": float(np.mean(expected)),
        "permutation_macro_mean": float(repeated_macro.mean()),
        "permutation_macro_ci95": [float(low), float(high)],
        "repetitions": repetitions,
    }
