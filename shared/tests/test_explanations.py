import pytest

from leadrank_model.pipeline import LinearModel


def test_grouped_linear_shap_reconstructs_score() -> None:
    model = LinearModel(
        {
            "version": "test",
            "format": "leadrank-linear-v1",
            "fields": ["pdays"],
            "intercept": -2,
            "terms": {
                "pdays": {"kind": "numeric", "impute": 3, "mean": 2, "scale": 2, "weight": 4},
                "pdays_never_contacted": {
                    "kind": "numeric",
                    "impute": 0,
                    "mean": 0,
                    "scale": 1,
                    "weight": -1,
                },
            },
            "calibration": {"slope": 0.5, "intercept": -1},
            "background_mean_terms": {"pdays": 0.25},
        }
    )
    explanation = model.explain({"pdays": 999}, version="test")
    assert explanation["raw_score"] == -1
    assert explanation["base_value"] + sum(explanation["contributions"].values()) == -1
    assert set(explanation["contributions"]) == {"pdays"}
    with pytest.raises(ValueError, match="unavailable"):
        model.explain({"pdays": 0}, version="old")
