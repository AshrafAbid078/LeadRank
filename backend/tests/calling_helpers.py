from datetime import UTC, datetime, timedelta

from campaign_helpers import command, create, csv_bytes, validated
from conftest import Browser

CREDENTIALS = {"email": "campaign-owner@example.com", "password": "long private test password"}


def login(browser):
    browser.bootstrap()
    assert browser.mutate("/auth/signin", CREDENTIALS).status_code == 200
    browser.bootstrap()


def advance(browser, auth_app, *, days=0, timestamp=None):
    auth_app[2][0] = timestamp if timestamp is not None else auth_app[2][0] + timedelta(days=days)
    login(browser)


def active(browser, auth_app, *, count=20, **settings):
    advance(browser, auth_app, timestamp=datetime(2030, 1, 10, 3, tzinfo=UTC))
    row = create(browser, **{"start_date": "2030-01-10", "duration_days": 5, **settings})

    def fixture(source):
        return [{**source[i % len(source)], "customer_id": f"LEAD_{i:05d}"} for i in range(count)]

    row = validated(browser, row, csv_bytes(browser, fixture))
    scored = command(browser, "/campaigns/" + row["id"] + "/score", {}, revision=row["revision"])
    assert scored.status_code == 200
    result = transition(browser, scored.json(), "Active")
    assert result.status_code == 200, result.text
    return result.json()


def transition(browser, row, target):
    return command(
        browser,
        "/campaigns/" + row["id"] + "/transitions",
        {"target": target},
        revision=row["revision"],
    )


def current(browser, row):
    response = browser.request("GET", "/campaigns/" + row["id"])
    assert response.status_code == 200
    return response.json()


def generate(browser, row, key=None):
    return command(browser, "/campaigns/" + row["id"] + "/daily-lists", {}, key=key)


def listed(browser, row, day="2030-01-10"):
    response = browser.request("GET", "/campaigns/" + row["id"] + "/daily-lists/" + day)
    assert response.status_code == 200, response.text
    return response.json()


def outcome(browser, row, item, code, *, day=None, revision=None, key=None):
    return command(
        browser,
        "/campaigns/" + row["id"] + "/attempts/" + item["id"] + "/outcome",
        {
            "outcome": code,
            "occurred_on": day or item["listed_on"],
            "revision": item["revision"] if revision is None else revision,
        },
        method="PUT",
        key=key,
    )


def second_client(auth_app):
    other = Browser(auth_app[0])
    login(other)
    return other


def reconciliation(browser, row):
    result = browser.request("GET", "/campaigns/" + row["id"] + "/ledger")
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["reconciled"] is True
    assert (
        data["campaign"]["reserved_minor"]
        == data["ledger_reserved_minor"]
        == data["pending_holds_minor"]
    )
    assert data["campaign"]["spent_minor"] == data["ledger_spent_minor"]
    return data
