from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from calling_helpers import (
    active,
    advance,
    current,
    generate,
    listed,
    outcome,
    reconciliation,
    second_client,
)
from psycopg import connect


def test_independent_ledger_worked_example_and_replay(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(
        browser,
        auth_app,
        budget_minor=10000,
        cost_per_call_minor=2000,
        daily_capacity=3,
        charge_failed_calls=False,
    )
    generate(browser, row)
    items = listed(browser, row)["items"]
    assert len(items) == 3
    assert outcome(browser, row, items[0], "subscribed").status_code == 200
    failed = outcome(browser, row, items[1], "call_failed")
    assert failed.status_code == 200
    assert outcome(browser, row, items[2], "not_contacted").status_code == 200
    summary = reconciliation(browser, row)["campaign"]
    assert (summary["spent_minor"], summary["reserved_minor"], summary["remaining_minor"]) == (
        2000,
        0,
        8000,
    )
    key = str(uuid4())
    corrected = outcome(browser, row, items[1], "no_response", revision=1, key=key)
    assert corrected.status_code == 200 and corrected.json()["spent_delta_minor"] == 2000
    replay = outcome(browser, row, items[1], "no_response", revision=1, key=key)
    assert replay.json() == corrected.json()
    assert reconciliation(browser, row)["campaign"]["spent_minor"] == 4000
    refunded = outcome(browser, row, items[1], "call_failed", revision=2)
    assert refunded.status_code == 200 and refunded.json()["spent_delta_minor"] == -2000
    # An old successful response can replay, but cannot undo the newer correction.
    assert outcome(browser, row, items[1], "no_response", revision=1, key=key).status_code == 200
    assert reconciliation(browser, row)["campaign"]["spent_minor"] == 2000
    assert outcome(browser, row, items[1], "no_response", revision=1).status_code == 409
    with connect(auth_app[1]) as db:
        assert (
            db.execute(
                "SELECT count(*) FROM outcome_revisions WHERE attempt_id=%s", (items[1]["id"],)
            ).fetchone()[0]
            == 3
        )
        assert (
            db.execute(
                "SELECT count(*) FROM budget_entries WHERE attempt_id=%s", (items[1]["id"],)
            ).fetchone()[0]
            == 4
        )


def test_concurrent_identical_settlement_charges_once(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    item = listed(browser, row)["items"][0]
    other = second_client(auth_app)
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(
            pool.map(lambda client: outcome(client, row, item, "subscribed"), [browser, other])
        )
    assert [reply.status_code for reply in replies] == [200, 200]
    assert sorted(reply.json()["status"] for reply in replies) == ["accepted", "unchanged"]
    state = reconciliation(browser, row)["campaign"]
    assert state["spent_minor"] == 2000 and state["reserved_minor"] == 4000
    with connect(auth_app[1]) as db:
        assert (
            db.execute(
                "SELECT count(*) FROM budget_entries WHERE attempt_id=%s", (item["id"],)
            ).fetchone()[0]
            == 2
        )


def test_conflicting_concurrent_outcomes_do_not_lose_holds(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, charge_failed_calls=False)
    generate(browser, row)
    item = listed(browser, row)["items"][0]
    other = second_client(auth_app)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(outcome, browser, row, item, "subscribed"),
            pool.submit(outcome, other, row, item, "call_failed"),
        ]
        replies = [future.result(timeout=10) for future in futures]
    assert sorted(reply.status_code for reply in replies) == [200, 409]
    state = reconciliation(browser, row)["campaign"]
    assert state["reserved_minor"] == 4000 and state["spent_minor"] in {0, 2000}


def test_historical_correction_preserves_later_actual_call_and_charge(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, count=1, charge_failed_calls=False)
    generate(browser, row)
    first = listed(browser, row)["items"][0]
    assert outcome(browser, row, first, "call_failed").status_code == 200
    advance(browser, auth_app, days=2)
    generate(browser, row)
    later = listed(browser, row, "2030-01-12")["items"][0]
    assert outcome(browser, row, later, "no_response").status_code == 200
    corrected = outcome(browser, row, first, "subscribed", revision=1)
    assert corrected.status_code == 200
    assert corrected.json()["spent_delta_minor"] == 2000
    assert corrected.json()["history"] == {
        "history_warning": True,
        "used_attempts": 2,
        "terminal": True,
    }
    state = reconciliation(browser, row)["campaign"]
    assert state["spent_minor"] == 4000 and state["state"] == "Completed"
    later_current = listed(browser, row, "2030-01-12")["items"][0]
    assert (
        later_current["id"] == later["id"]
        and later_current["outcome"] == "no_response"
        and later_current["charge_minor"] == 2000
    )
    assert generate(browser, row).json()["list"]["id"] == later["list_id"]
    advance(browser, auth_app, days=1)
    assert generate(browser, row).status_code == 409


def test_historical_final_preserves_pending_assignment_until_release(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, count=1)
    generate(browser, row)
    first = listed(browser, row)["items"][0]
    outcome(browser, row, first, "no_response")
    advance(browser, auth_app, days=2)
    generate(browser, row)
    pending = listed(browser, row, "2030-01-12")["items"][0]
    corrected = outcome(browser, row, first, "subscribed", revision=1)
    assert corrected.status_code == 200 and corrected.json()["history"]["history_warning"] is True
    state = current(browser, row)
    assert state["state"] == "Active" and state["reserved_minor"] == 2000
    assert outcome(browser, row, pending, "not_contacted").status_code == 200
    assert current(browser, row)["state"] == "Completed"
    reconciliation(browser, row)


def test_unaﬀordable_correction_is_atomic_and_refund_does_not_reopen(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, budget_minor=2000, daily_capacity=1, charge_failed_calls=False)
    generate(browser, row)
    first = listed(browser, row)["items"][0]
    outcome(browser, row, first, "call_failed")
    advance(browser, auth_app, days=1)
    generate(browser, row)
    held = listed(browser, row, "2030-01-11")["items"][0]
    assert outcome(browser, row, first, "subscribed", revision=1).status_code == 409
    assert reconciliation(browser, row)["campaign"]["spent_minor"] == 0
    assert outcome(browser, row, held, "not_contacted").status_code == 200
    assert outcome(browser, row, first, "subscribed", revision=1).status_code == 200
    assert current(browser, row)["completion_reason"] == "budget_exhausted"
    assert outcome(browser, row, first, "call_failed", revision=2).status_code == 200
    state = current(browser, row)
    assert state["state"] == "Completed" and state["spent_minor"] == 0
    assert generate(browser, row).json()["list"]["id"] == held["list_id"]
    advance(browser, auth_app, days=1)
    assert generate(browser, row).status_code == 409
    reconciliation(browser, row)


def test_historical_release_correction_can_exceed_cap_without_erasing_calls(
    campaign_browser, auth_app
):
    browser = campaign_browser
    row = active(
        browser, auth_app, count=1, duration_days=10, max_attempts=2, charge_failed_calls=False
    )
    generate(browser, row)
    first = listed(browser, row)["items"][0]
    outcome(browser, row, first, "not_contacted")
    advance(browser, auth_app, days=1)
    generate(browser, row)
    second = listed(browser, row, "2030-01-11")["items"][0]
    outcome(browser, row, second, "no_response")
    advance(browser, auth_app, days=2)
    generate(browser, row)
    third = listed(browser, row, "2030-01-13")["items"][0]
    outcome(browser, row, third, "no_response")
    corrected = outcome(browser, row, first, "call_failed", revision=1)
    assert corrected.status_code == 200 and corrected.json()["history"]["used_attempts"] == 3
    assert corrected.json()["history"]["history_warning"] is True
    assert current(browser, row)["state"] == "Completed"
    reconciliation(browser, row)


def test_outcome_dates_and_history_scope(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    item = listed(browser, row)["items"][0]
    for day in ("2030-01-09", "2030-01-11"):
        assert outcome(browser, row, item, "subscribed", day=day).status_code == 422
    advance(browser, auth_app, days=1)
    assert outcome(browser, row, item, "not_contacted", day="2030-01-11").status_code == 422
    result = outcome(browser, row, item, "no_response", day="2030-01-11")
    assert result.status_code == 200
    history = browser.request(
        "GET", "/campaigns/" + row["id"] + "/attempts/" + item["id"] + "/history"
    ).json()
    assert history["items"][0]["occurred_on"] == "2030-01-11"
    assert history["items"][0]["revision"] == 1
