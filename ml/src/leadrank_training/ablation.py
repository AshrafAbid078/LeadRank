from dataclasses import replace

from leadrank_model.schema import ECONOMIC_FIELDS

from .estimators import Candidate

ABLATIONS = {
    "a": {
        "a_no_history": {"pdays", "previous", "poutcome"},
        "a_no_age_marital": {"age", "marital"},
    },
    "b": {
        "b_no_economic": set(ECONOMIC_FIELDS),
        "b_no_contact_calendar": {"contact", "month", "day_of_week"},
    },
}


def matched_ablations(parent: Candidate) -> list[Candidate]:
    return [
        replace(
            parent,
            variant=name,
            fields=tuple(field for field in parent.fields if field not in drop),
        )
        for name, drop in ABLATIONS[parent.variant].items()
    ]
