"""The approved 90-day completed-data boundary, independent of persistence."""

from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.domain.lifecycle import end_date

DAYS = 90


def completion(row: dict[str, Any]) -> datetime | None:
    closed = row.get("completed_at")
    if row["state"] in {"Active", "Paused"} or row.get("completion_reason") == "end_date_reached":
        boundary = datetime.combine(
            end_date(row), time.min, tzinfo=ZoneInfo(row["time_zone"])
        ).astimezone(UTC)
        return min(boundary, closed) if closed else boundary
    if closed:
        return closed
    if row["state"] == "Completed":
        return row["updated_at"]
    return None


def expires_at(row: dict[str, Any]) -> datetime | None:
    if row.get("retention_expires_at") is not None:
        return row["retention_expires_at"]
    closed = completion(row)
    if closed is None:
        return None
    try:
        return closed.astimezone(UTC) + timedelta(days=DAYS)
    except OverflowError:
        return datetime.max.replace(tzinfo=UTC)


def expired(row: dict[str, Any], timestamp: datetime) -> bool:
    expiry = expires_at(row)
    return row.get("data_purged_at") is not None or (expiry is not None and timestamp >= expiry)
