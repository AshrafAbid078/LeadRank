from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.retention import expired, expires_at


@pytest.mark.parametrize("month", [1, 9])
def test_elapsed_retention_does_not_gain_or_lose_a_dst_hour(month):
    closed = datetime(2030, month, 10, 12, tzinfo=ZoneInfo("America/New_York"))
    row = {"state": "Completed", "completed_at": closed}
    expected = closed.astimezone(UTC) + timedelta(hours=2160)
    assert expires_at(row) == expected
    assert not expired(row, expected - timedelta(microseconds=1))
    assert expired(row, expected)
