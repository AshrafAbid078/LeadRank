from pydantic import Field, field_validator

from app.schemas.auth import Input
from app.schemas.campaigns import Money, Positive


class ScenarioInputs(Input):
    budget_minor: Money
    cost_per_call_minor: Money = Field(gt=0)
    daily_capacity: Positive
    duration_days: Positive
    value_per_subscription_minor: Money


class CompareRequest(Input):
    scenarios: list[ScenarioInputs] = Field(min_length=1, max_length=2)


class SaveScenario(Input):
    name: str = Field(min_length=1, max_length=120)
    inputs: ScenarioInputs
    model_version: str = Field(min_length=1, max_length=120)
    ranking_revision: int = Field(ge=0, strict=True)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("Use a nonempty name without control characters.")
        return value
