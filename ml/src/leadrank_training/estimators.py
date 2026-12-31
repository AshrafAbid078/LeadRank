from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from leadrank_model.features import prepare_inputs, transformed_fields
from leadrank_model.schema import CATEGORICAL_DOMAINS

from .baselines import fit_logistic, labels, records
from .preprocessing import preprocessor

FAMILIES = ("logistic", "forest", "xgboost", "catboost")


@dataclass(frozen=True)
class Candidate:
    family: str
    variant: str
    fields: tuple[str, ...]
    parameters: dict
    number: int

    @property
    def name(self) -> str:
        return f"{self.family}/{self.variant}/{self.number}"


def native_input(rows: list[dict], fields: tuple[str, ...]) -> pd.DataFrame:
    columns = transformed_fields(fields)
    frame = pd.DataFrame(prepare_inputs(rows, fields=fields), columns=columns)
    return frame.astype({name: float for name in columns if name not in CATEGORICAL_DOMAINS})


@dataclass
class FittedCandidate:
    candidate: Candidate
    estimator: Any

    def score_records(self, rows: list[dict]) -> tuple[np.ndarray, np.ndarray]:
        family = self.candidate.family
        model = self.estimator
        inputs = native_input(rows, self.candidate.fields) if family == "catboost" else rows
        if not np.array_equal(model.classes_, [0, 1]):
            raise ValueError("Expected binary estimator classes 0 and 1.")
        probability = np.asarray(model.predict_proba(inputs)[:, 1], dtype=float)
        if family == "catboost":
            raw = model.predict(inputs, prediction_type="RawFormulaVal")
        elif family == "xgboost":
            raw = model.predict(inputs, output_margin=True)
        elif family == "logistic":
            raw = model.decision_function(inputs)
        else:
            raw = probability
        return np.asarray(raw, dtype=float), probability

    def score(self, frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        return self.score_records(records(frame, self.candidate.fields))


def fit_candidate(
    candidate: Candidate, train: pd.DataFrame, *, seed: int, threads: int
) -> FittedCandidate:
    fields, options, family = candidate.fields, candidate.parameters, candidate.family
    if family == "logistic":
        return FittedCandidate(candidate, fit_logistic(train, fields, options, seed))

    rows = records(train, fields)
    outcomes = labels(train)
    if family == "catboost":
        from catboost import CatBoostClassifier

        model = CatBoostClassifier(
            **options,
            cat_features=[name for name in fields if name in CATEGORICAL_DOMAINS],
            loss_function="Logloss",
            task_type="CPU",
            thread_count=threads,
            random_seed=seed,
            has_time=True,
            verbose=False,
            allow_writing_files=False,
        )
        model.fit(native_input(rows, fields), outcomes)
    else:
        if family == "forest":
            estimator = RandomForestClassifier(**options, random_state=seed, n_jobs=threads)
        elif family == "xgboost":
            from xgboost import XGBClassifier

            estimator = XGBClassifier(
                **options,
                random_state=seed,
                n_jobs=threads,
                tree_method="hist",
                objective="binary:logistic",
                eval_metric="logloss",
                subsample=0.9,
                colsample_bytree=0.9,
            )
        else:
            raise ValueError(f"Unknown estimator family {family}.")
        model = Pipeline(
            [
                ("input", FunctionTransformer(prepare_inputs, kw_args={"fields": fields})),
                ("preprocessing", preprocessor(fields)),
                ("model", estimator),
            ]
        )
        model.fit(rows, outcomes)
    return FittedCandidate(candidate, model)
