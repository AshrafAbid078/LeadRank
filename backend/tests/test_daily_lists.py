from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest
from calling_helpers import (
    active,
    advance,
    current,
    generate,
    listed,
    outcome,
    reconciliation,
    second_client,
    transition,
)
from campaign_helpers import command, create, validated
from psycopg import connect


def test_retry_priority_affordability_and_concurrent_daily_generation(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(
        browser,
        auth_app,
        budget_minor=4500,
        cost_per_call_minor=2000,
        daily_capacity=3,
        charge_failed_calls=False,
    )
    assert generate(browser, row).status_code == 201
    first = listed(browser, row)["items"]
    assert len(first) == 2
    assert outcome(browser, row, first[0], "not_contacted").status_code == 200
    assert outcome(browser, row, first[1], "call_failed").status_code == 200
    assert generate(browser, row).status_code == 200
    assert len(listed(browser, row)["items"]) == 2
    advance(browser, auth_app, days=2)
    other = second_client(auth_app)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda client: generate(client, row), [browser, other]))
    assert sorted(item.status_code for item in results) == [200, 201]
    assert results[0].json()["list"]["id"] == results[1].json()["list"]["id"]
    today = listed(browser, row, "2030-01-12")
    assert [item["id"] for item in today["items"]] != [item["id"] for item in first]
    assert [item["customer_id"] for item in today["items"]] == [
        first[1]["customer_id"],
        first[0]["customer_id"],
    ]
    assert [item["attempt_sequence"] for item in today["items"]] == [2, 1]
    ledger = reconciliation(browser, row)
    assert ledger["campaign"]["reserved_minor"] == 4000
    assert ledger["campaign"]["remaining_minor"] == 500


@pytest.mark.parametrize("maximum_attempts", [2, 3])
def test_pause_resume_future_retry_and_attempt_cap(campaign_browser, auth_app, maximum_attempts):
    browser = campaign_browser
    row = active(
        browser, auth_app, count=1, max_attempts=maximum_attempts, charge_failed_calls=False
    )
    generate(browser, row)
    first = listed(browser, row)["items"][0]
    assert outcome(browser, row, first, "no_response").status_code == 200
    assert current(browser, row)["state"] == "Active"
    assert listed(browser, row)["next_due"] == "2030-01-12"
    advance(browser, auth_app, days=1)
    paused = transition(browser, current(browser, row), "Paused").json()
    assert paused["state"] == "Paused"
    assert generate(browser, row).status_code == 409
    advance(browser, auth_app, days=2)
    resumed = transition(browser, current(browser, row), "Active").json()
    assert resumed["end_date_exclusive"] == row["end_date_exclusive"]
    assert generate(browser, row).status_code == 201
    second = listed(browser, row, "2030-01-13")["items"][0]
    assert second["attempt_sequence"] == 2
    assert outcome(browser, row, second, "call_failed").status_code == 200
    closed = current(browser, row)
    assert closed["state"] == "Completed" and closed["completion_reason"] == "no_eligible_leads"
    reconciliation(browser, row)


def test_local_midnight_expiry_holds_and_late_settlement(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, duration_days=1, daily_capacity=1)
    # Asia/Dhaka reaches midnight while UTC is still on the previous date.
    advance(browser, auth_app, timestamp=datetime(2030, 1, 10, 17, 59, tzinfo=UTC))
    assert generate(browser, row).json()["list"]["local_date"] == "2030-01-10"
    attempt = listed(browser, row)["items"][0]
    auth_app[2][0] = datetime(2030, 1, 10, 18, 1, tzinfo=UTC)
    assert generate(browser, row).status_code == 409
    with connect(auth_app[1]) as db:
        assert (
            db.execute("SELECT state FROM campaigns WHERE id=%s", (row["id"],)).fetchone()[0]
            == "Completed"
        )
    closed = current(browser, row)
    assert closed["state"] == "Completed" and closed["completion_reason"] == "end_date_reached"
    assert closed["reserved_minor"] == 2000
    assert transition(browser, closed, "Archived").status_code == 409
    assert outcome(browser, row, attempt, "subscribed", day="2030-01-10").status_code == 200
    closed = current(browser, row)
    assert closed["spent_minor"] == 2000 and closed["reserved_minor"] == 0
    assert transition(browser, closed, "Archived").status_code == 200
    assert (
        outcome(browser, row, attempt, "not_subscribed", revision=1, day="2030-01-10").status_code
        == 409
    )
    reconciliation(browser, row)


def test_activation_before_start_and_ended_activation_rejection(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, start_date="2030-01-11")
    assert row["state"] == "Active"
    assert generate(browser, row).status_code == 409
    assert listed(browser, row)["next_due"] == "2030-01-11"
    advance(browser, auth_app, days=1)
    assert generate(browser, row).status_code == 201
    expired = validated(browser, create(browser, start_date="2030-01-01", duration_days=5))
    scored = command(
        browser, "/campaigns/" + expired["id"] + "/score", {}, revision=expired["revision"]
    ).json()
    assert transition(browser, scored, "Active").status_code == 409
    assert current(browser, scored)["state"] == "Scored"


def test_list_pagination_and_cross_date_cursor(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, daily_capacity=3)
    generate(browser, row)
    base = "/campaigns/" + row["id"] + "/daily-lists/"
    first = browser.request("GET", base + "2030-01-10?limit=1").json()
    second = browser.request(
        "GET", base + "2030-01-10?limit=1&cursor=" + first["next_cursor"]
    ).json()
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert (
        browser.request("GET", base + "2030-01-11?cursor=" + first["next_cursor"]).status_code
        == 400
    )
