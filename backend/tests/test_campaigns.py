from datetime import UTC, date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from campaign_helpers import SETTINGS, command, create, validated
from psycopg import connect

from app.services.campaigns import summary


@pytest.mark.parametrize("offset_hours", [0, 6])
def test_campaign_response_timestamps_have_one_utc_representation(offset_hours):
    instant = datetime(2027, 1, 1, tzinfo=UTC).astimezone(timezone(timedelta(hours=offset_hours)))
    result = summary(
        {
            **SETTINGS,
            "start_date": date(2030, 1, 1),
            "state": "Scored",
            "reserved_minor": 0,
            "spent_minor": 0,
            "created_at": instant,
            "updated_at": instant,
            "scored_at": instant,
        }
    )
    for field in ("created_at", "updated_at", "scored_at"):
        assert result[field] == "2027-01-01T00:00:00+00:00"
    assert result["start_date"] == "2030-01-01"


def test_defaults_settings_copy_archive_and_delete(campaign_browser, auth_app):
    browser = campaign_browser
    row = create(browser, charge_failed_calls=False)
    assert row["state"] == "Draft" and row["revision"] == 0
    assert row["retry_interval_days"] == 2 and row["max_attempts"] == 3
    assert row["time_zone"] == "Asia/Dhaka" and row["charge_failed_calls"] is False
    assert row["end_date_exclusive"] == "2030-01-08"
    assert row["remaining_minor"] == row["budget_minor"]
    updated = command(
        browser, "/campaigns/" + row["id"], {"name": "Updated"}, method="PATCH", revision=0
    )
    assert updated.status_code == 200 and updated.json()["revision"] == 1
    assert (
        command(
            browser, "/campaigns/" + row["id"], {"name": "Stale"}, method="PATCH", revision=0
        ).status_code
        == 409
    )
    row = validated(browser, updated.json())
    assert (
        command(
            browser,
            "/campaigns/" + row["id"],
            {"name": "Locked"},
            method="PATCH",
            revision=row["revision"],
        ).status_code
        == 409
    )
    duplicate = command(browser, "/campaigns/" + row["id"] + "/duplicate", {})
    assert duplicate.status_code == 201
    copied = duplicate.json()
    assert copied["state"] == "Draft" and copied["current_import_id"] is None
    assert copied["charge_failed_calls"] is False
    assert copied["spent_minor"] == copied["reserved_minor"] == 0
    assert (
        command(
            browser,
            "/campaigns/" + row["id"] + "/transitions",
            {"target": "Archived"},
            revision=row["revision"],
        ).status_code
        == 409
    )
    archived = command(
        browser, "/campaigns/" + copied["id"] + "/transitions", {"target": "Archived"}, revision=0
    )
    assert archived.status_code == 200
    assert copied["id"] not in [
        item["id"] for item in browser.request("GET", "/campaigns").json()["items"]
    ]
    assert len(browser.request("GET", "/campaigns?include_archived=true").json()["items"]) == 2
    assert (
        command(
            browser,
            "/campaigns/" + copied["id"],
            {"confirmation": "delete"},
            method="DELETE",
            revision=1,
        ).status_code
        == 422
    )
    assert (
        command(
            browser,
            "/campaigns/" + copied["id"],
            {"confirmation": "DELETE"},
            method="DELETE",
            revision=1,
        ).status_code
        == 204
    )
    assert browser.request("GET", "/campaigns/" + copied["id"]).status_code == 404
    # Existing P5 deletion now cascades the new owned tables too.
    assert (
        browser.mutate(
            "/account",
            {"password": "long private test password", "confirmation": "DELETE"},
            "DELETE",
        ).status_code
        == 204
    )
    with connect(auth_app[1]) as db:
        for table in ("campaigns", "imports", "leads", "predictions", "command_receipts"):
            assert db.execute("SELECT count(*) FROM " + table).fetchone()[0] == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"cost_per_call_minor": 0},
        {"budget_minor": -1},
        {"daily_capacity": True},
        {"duration_days": 0},
        {"retry_interval_days": 0},
        {"max_attempts": 0},
        {"budget_minor": 1.5},
        {"time_zone": "Not/AZone"},
        {"name": " "},
        {"start_date": "9999-12-31"},
        {"owner_id": str(uuid4())},
        {"reserved_minor": 100},
        {"charge_failed_calls": "false"},
    ],
)
def test_invalid_campaign_settings_are_rejected(campaign_browser, changes):
    response = command(campaign_browser, "/campaigns", {**SETTINGS, **changes})
    assert response.status_code == 422
    assert campaign_browser.request("GET", "/campaigns").json()["items"] == []


def test_command_receipts_and_bounded_list_cursor(campaign_browser):
    browser = campaign_browser
    key = str(uuid4())
    first = command(browser, "/campaigns", SETTINGS, key=key)
    second = command(browser, "/campaigns", SETTINGS, key=key)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert (
        command(browser, "/campaigns", {**SETTINGS, "name": "Different"}, key=key).status_code
        == 409
    )
    create(browser, name="Second")
    page = browser.request("GET", "/campaigns?limit=1").json()
    assert len(page["items"]) == 1 and page["next_cursor"]
    following = browser.request("GET", "/campaigns?limit=1&cursor=" + page["next_cursor"]).json()
    assert following["items"][0]["id"] != page["items"][0]["id"]
    assert browser.request("GET", "/campaigns?limit=201").status_code == 422
    assert (
        browser.request(
            "GET", "/campaigns?include_archived=true&cursor=" + page["next_cursor"]
        ).status_code
        == 400
    )
