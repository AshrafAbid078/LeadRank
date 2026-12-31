from math import isnan

import pytest

from leadrank_model.features import prepare_inputs, transformed_fields
from leadrank_model.schema import EXCLUDED, SET_A, SET_B


def test_pdays_sentinel_preserves_independent_history() -> None:
    fields = ("default", "pdays", "previous")
    rows = [
        {"default": " Unknown ", "pdays": 999, "previous": 3, "duration": 120, "y": "yes"},
        {"default": "no", "pdays": 0, "previous": 1},
        {"default": "yes", "pdays": 9, "previous": 2},
    ]
    output = prepare_inputs(rows, fields=fields)
    assert transformed_fields(fields) == (*fields, "pdays_never_contacted")
    assert output[0][0] == "unknown" and isnan(output[0][1])
    assert output[0][2:] == [3.0, 1.0]
    assert output[1:] == [["no", 0.0, 1.0, 0.0], ["yes", 9.0, 2.0, 0.0]]
    assert not set(SET_A + SET_B) & EXCLUDED


@pytest.mark.parametrize("value", [None, "", "inf", "nan", -1, 1.25, True])
def test_invalid_elapsed_day_is_rejected(value: object) -> None:
    with pytest.raises(ValueError, match="pdays"):
        prepare_inputs([{"pdays": value}], fields=("pdays",))


def test_unseen_valid_category_can_pass_schema_but_invalid_category_cannot() -> None:
    assert prepare_inputs([{"month": "nov"}], fields=("month",)) == [["nov"]]
    with pytest.raises(ValueError, match="month"):
        prepare_inputs([{"month": "unknown"}], fields=("month",))
    with pytest.raises(ValueError, match="allowed fields"):
        prepare_inputs([{"duration": 5}], fields=("duration",))
