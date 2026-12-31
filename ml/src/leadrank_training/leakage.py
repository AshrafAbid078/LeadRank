from leadrank_model.schema import EXCLUDED as EXCLUDED
from leadrank_model.schema import SET_A as SET_A
from leadrank_model.schema import SET_B as SET_B
from leadrank_model.schema import validate_fields

from .source import COLUMNS


def check_feature_sets() -> None:
    for features in (SET_A, SET_B):
        validate_fields(features)
        if set(features) & EXCLUDED or not set(features) <= set(COLUMNS):
            raise ValueError("Feature set includes blocked or unknown source columns.")
