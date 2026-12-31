import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier

import leadrank_model


def test_offline_environment_runs_a_synthetic_baseline() -> None:
    features = pd.DataFrame({"prior_calls": [0, 1, 0, 2]})
    labels = np.array([0, 0, 0, 1])
    estimator = DummyClassifier(strategy="prior").fit(features, labels)

    assert leadrank_model.__name__ == "leadrank_model"
    assert estimator.predict_proba(features.iloc[:1]).tolist() == [[0.75, 0.25]]
