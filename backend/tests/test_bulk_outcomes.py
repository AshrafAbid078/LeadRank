import csv
import io
from uuid import uuid4

import pytest
from calling_helpers import active, generate, listed, outcome, reconciliation
from campaign_helpers import command
from fastapi import HTTPException
from psycopg import connect

from app.services.outcome_imports import parse


def payload(records):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["attempt_id", "revision", "outcome", "occurred_on"])
    writer.writerows(records)
    return buffer.getvalue().encode()


def upload(browser, row, data, key=None):
    return browser.request(
        "POST",
        "/campaigns/" + row["id"] + "/outcomes/import",
        files={"file": ("outcomes.csv", data, "text/csv")},
        headers={
            "Origin": "http://test",
            "X-CSRF-Token": browser.csrf,
            "Idempotency-Key": key or str(uuid4()),
        },
    )


def test_mixed_rows_reject_duplicates_stale_and_foreign_without_discarding_good_rows(
    campaign_browser, auth_app
):
    browser = campaign_browser
    row = active(browser, auth_app, charge_failed_calls=False)
    generate(browser, row)
    items = listed(browser, row)["items"]
    outcome(browser, row, items[0], "subscribed")
    outcome(browser, row, items[1], "call_failed")
    repeated = str(uuid4())
    data = payload(
        [
            [items[0]["id"], 0, "subscribed", "2030-01-10"],
            [items[1]["id"], 0, "no_response", "2030-01-10"],
            [items[2]["id"], 0, "no_response", "2030-01-10"],
            [str(uuid4()), 0, "no_response", "2030-01-10"],
            [repeated, 0, "no_response", "2030-01-10"],
            [repeated, 0, "subscribed", "2030-01-10"],
            [str(uuid4()), 0, "unsupported", "2030-01-10"],
        ]
    )
    key = str(uuid4())
    result = upload(browser, row, data, key)
    assert result.status_code == 200, result.text
    batch = result.json()
    assert batch["counts"] == dict(total=7, accepted=1, unchanged=1, rejected=5, pending=0)
    assert batch["complete"] is True
    reasons = [
        item["result"].get("code") for item in batch["items"] if item["status"] == "rejected"
    ]
    assert (
        reasons.count("duplicate_attempt") == 2
        and "conflict" in reasons
        and "unavailable_attempt" in reasons
    )
    assert upload(browser, row, data, key).json()["counts"] == batch["counts"]
    assert (
        upload(browser, row, data.replace(b"unsupported", b"no_response"), key).status_code == 409
    )
    state = reconciliation(browser, row)["campaign"]
    assert state["spent_minor"] == 4000 and state["reserved_minor"] == 0
    with connect(auth_app[1]) as db:
        assert (
            db.execute(
                "SELECT count(*) FROM outcome_import_rows WHERE payload IS NOT NULL"
            ).fetchone()[0]
            == 0
        )


def test_structural_failure_changes_no_outcome(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    item = listed(browser, row)["items"][0]
    data = payload([[item["id"], 0, "subscribed", "2030-01-10"]]) + b"bad,extra\n"
    assert upload(browser, row, data).status_code == 400
    state = reconciliation(browser, row)["campaign"]
    assert state["spent_minor"] == 0 and state["reserved_minor"] == 6000
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM outcome_revisions").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM outcome_imports").fetchone()[0] == 0


def test_bounded_chunks_resume_and_explicit_range_replay(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, count=201, budget_minor=1000000, daily_capacity=201)
    generate(browser, row)
    # Read all three pages without relying on a database fixture's internal row order.
    base = "/campaigns/" + row["id"] + "/daily-lists/2030-01-10"
    items = []
    cursor = None
    while True:
        page = browser.request(
            "GET", base + "?limit=200" + ("&cursor=" + cursor if cursor else "")
        ).json()
        items.extend(page["items"])
        cursor = page["next_cursor"]
        if not cursor:
            break
    data = payload([[item["id"], 0, "not_contacted", item["listed_on"]] for item in items])
    key = str(uuid4())
    first = upload(browser, row, data, key)
    assert first.status_code == 200, first.text
    batch = first.json()
    assert batch["counts"] == dict(total=201, accepted=200, unchanged=0, rejected=0, pending=1)
    assert batch["next_pending_record"] == 202 and batch["complete"] is False
    retry = upload(browser, row, data, key).json()
    assert retry["counts"] == batch["counts"]
    path = "/campaigns/" + row["id"] + "/outcomes/imports/" + batch["id"]
    replay = command(browser, path + "/process", {"start_record": 2}).json()
    assert replay["counts"] == batch["counts"]
    final = command(browser, path + "/process", {"start_record": 202})
    assert final.status_code == 200 and final.json()["counts"]["accepted"] == 201
    assert final.json()["complete"] is True
    page = browser.request("GET", path + "?limit=1").json()
    assert len(page["items"]) == 1 and page["next_cursor"]
    next_page = browser.request("GET", path + "?limit=1&cursor=" + page["next_cursor"]).json()
    assert next_page["items"][0]["record_number"] == 3
    state = reconciliation(browser, row)["campaign"]
    assert state["spent_minor"] == state["reserved_minor"] == 0
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM budget_entries").fetchone()[0] == 402


def test_outcome_record_limit_is_inclusive():
    data = payload([[str(uuid4()), 0, "no_response", "2030-01-10"] for _ in range(50000)])
    _, rows = parse(io.BytesIO(data))
    assert len(rows) == 50000
    with pytest.raises(HTTPException) as error:
        parse(io.BytesIO(data + (str(uuid4()) + ",0,no_response,2030-01-10\n").encode()))
    assert error.value.status_code == 413


def test_outcome_byte_limit_preserves_rejected_row_privacy(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    prefix = b"attempt_id,revision,outcome,occurred_on\n" + str(uuid4()).encode() + b",0,"
    suffix = b",2030-01-10\n"
    data = prefix + b"x" * (10_000_000 - len(prefix) - len(suffix)) + suffix
    response = upload(browser, row, data)
    assert response.status_code == 200
    assert response.json()["counts"] == dict(
        total=1, accepted=0, unchanged=0, rejected=1, pending=0
    )
    assert len(response.content) < 2000
    assert upload(browser, row, data + b" ").status_code == 413
    assert reconciliation(browser, row)["campaign"]["spent_minor"] == 0
