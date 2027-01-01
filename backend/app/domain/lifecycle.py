from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

RANKED_STATES = {"Scored", "Active", "Paused", "Completed", "Archived"}
CALLING_STATES = {"Active", "Paused", "Completed"}


def local_day(campaign: dict[str, Any], timestamp: datetime) -> date:
    return timestamp.astimezone(ZoneInfo(campaign["time_zone"])).date()


def end_date(campaign: dict[str, Any]) -> date:
    return campaign["start_date"] + timedelta(days=campaign["duration_days"])


def automatic_reason(campaign: dict[str, Any], today: date, next_due: date | None) -> str | None:
    if campaign["state"] not in {"Active", "Paused"}:
        return None
    if today >= end_date(campaign):
        return "end_date_reached"
    if campaign["reserved_minor"]:
        return None
    if campaign["budget_minor"] - campaign["spent_minor"] < campaign["cost_per_call_minor"]:
        return "budget_exhausted"
    if next_due is None or next_due >= end_date(campaign):
        return "no_eligible_leads"
    return None
