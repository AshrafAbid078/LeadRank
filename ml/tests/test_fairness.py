import numpy as np
import pandas as pd

from leadrank_model.schema import SET_A
from leadrank_training.ablation import matched_ablations
from leadrank_training.estimators import Candidate
from leadrank_training.fairness import group_review
from leadrank_training.selection import eligible


def test_ablations_keep_parameters_and_remove_sensitive_inputs() -> None:
    base = Candidate("forest", "a", SET_A, {"max_depth": 5}, 1)
    history, sensitive = matched_ablations(base)
    assert not set(history.fields) & {"pdays", "previous", "poutcome"}
    assert not set(sensitive.fields) & {"age", "marital"}
    assert sensitive.parameters == base.parameters
    assert eligible(sensitive.variant) and not eligible("b_no_economic")


def test_small_groups_and_incomplete_groups_do_not_publish_rates() -> None:
    frame = pd.DataFrame(
        {
            "age": [25] * 2 + [35] * 49,
            "marital": ["single"] * 51,
            "y": ["yes", "no"] * 25 + ["yes"],
            "row_ordinal": range(1, 52),
        }
    )
    report = group_review(frame, np.arange(51), np.full(51, 0.1), batch_size=50, k=10)
    assert report["rows"] == 50
    assert report["selection_rate"] == 0.2
    assert report["groups"]["age"]["Under 30"] == {"status": "insufficient_support"}
    assert report["groups"]["marital"]["single"]["precision"] is None
