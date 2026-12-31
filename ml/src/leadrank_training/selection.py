from .calibration import METHODS
from .estimators import FAMILIES


def eligible(variant: str) -> bool:
    return variant in {"a", "a_no_history", "a_no_age_marital"}


def winner_key(report: dict) -> tuple:
    return (
        -report["evaluation"]["primary_summary"]["mean"],
        len(report["candidate"]["fields"]),
        FAMILIES.index(report["candidate"]["family"]),
        report["candidate"]["name"],
    )


def choose_mapping(probability_results: dict) -> str:
    return min(
        METHODS,
        key=lambda name: (
            probability_results[name]["log_loss"],
            probability_results[name]["brier"],
            METHODS.index(name),
        ),
    )
