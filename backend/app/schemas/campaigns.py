from datetime import date, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, StrictBool, StrictInt, field_validator, model_validator

from app.schemas.auth import Input

Money = Annotated[StrictInt, Field(ge=0, le=9_007_199_254_740_991)]
Positive = Annotated[StrictInt, Field(gt=0, le=2_147_483_647)]


class CampaignSettings(Input):
    name: str = Field(min_length=1, max_length=120)
    budget_minor: Money
    cost_per_call_minor: Money = Field(gt=0)
    daily_capacity: Positive
    start_date: date
    duration_days: Positive
    time_zone: str = "Asia/Dhaka"
    value_per_subscription_minor: Money
    charge_failed_calls: StrictBool = True
    retry_interval_days: Positive = 2
    max_attempts: Positive = 3

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("Use a nonempty campaign name without control characters.")
        return value

    @field_validator("time_zone")
    @classmethod
    def valid_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Use an IANA time zone.") from exc
        return value

    @model_validator(mode="after")
    def valid_end(self):
        try:
            self.start_date + timedelta(days=self.duration_days)
        except OverflowError as exc:
            raise ValueError("Campaign end date is outside the supported calendar.") from exc
        return self


class DuplicateRequest(Input):
    name: str | None = Field(default=None, min_length=1, max_length=120)


class Counts(Input):
    total: StrictInt
    eligible: StrictInt
    duplicate: StrictInt
    invalid: StrictInt
    restricted: StrictInt


class AcceptRequest(Input):
    counts: Counts


class TransitionRequest(Input):
    target: Literal["Draft", "Archived", "Active", "Paused", "Completed"]


class DeleteCampaignRequest(Input):
    confirmation: Literal["DELETE"]
