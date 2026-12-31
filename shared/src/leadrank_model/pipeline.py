from math import exp, isclose, isfinite

from .features import prepare_inputs, transformed_fields


def sigmoid(value: float) -> float:
    if value >= 0:
        return 1 / (1 + exp(-value))
    exponential = exp(value)
    return exponential / (1 + exponential)


class LinearModel:
    """Portable additive logistic estimator with a frozen sigmoid mapping."""

    def __init__(self, specification: dict):
        self.specification = specification
        self.version = specification["version"]
        self.fields = tuple(specification["fields"])
        self.columns = transformed_fields(self.fields)
        if specification["format"] != "leadrank-linear-v1":
            raise ValueError("Unsupported model format.")
        if set(specification["terms"]) != set(self.columns):
            raise ValueError("Model terms differ from its declared features.")

    def terms(self, row: dict) -> dict[str, float]:
        values = prepare_inputs([row], fields=self.fields)[0]
        result = {field: 0.0 for field in self.fields}
        for name, value in zip(self.columns, values, strict=True):
            term = self.specification["terms"][name]
            if term["kind"] == "category":
                contribution = term["weights"].get(value, 0.0)
            else:
                number = float(value)
                if not isfinite(number):
                    number = term["impute"]
                contribution = (number - term["mean"]) / term["scale"] * term["weight"]
            result["pdays" if name == "pdays_never_contacted" else name] += contribution
        return result

    def score(self, rows: list[dict]) -> tuple[list[float], list[float]]:
        raw = [self.specification["intercept"] + sum(self.terms(row).values()) for row in rows]
        mapping = self.specification["calibration"]
        probabilities = [sigmoid(mapping["intercept"] + mapping["slope"] * value) for value in raw]
        if not all(isfinite(value) for value in raw):
            raise ValueError("Nonfinite model output.")
        return raw, probabilities

    def explain(self, row: dict, *, version: str) -> dict:
        if version != self.version:
            raise ValueError("Explanation version is unavailable.")
        background = self.specification["background_mean_terms"]
        contributions = {
            field: value - background[field] for field, value in self.terms(row).items()
        }
        baseline = self.specification["intercept"] + sum(background.values())
        raw = self.score([row])[0][0]
        if not isclose(baseline + sum(contributions.values()), raw, rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError("Explanation does not reconstruct the raw score.")
        return {
            "version": version,
            "units": "raw_log_odds",
            "base_value": baseline,
            "contributions": contributions,
            "raw_score": raw,
        }
