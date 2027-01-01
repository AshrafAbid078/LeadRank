import csv
import io
from uuid import uuid4

from calling_helpers import active, generate, listed, outcome, reconciliation
from campaign_helpers import command
from conftest import Browser
from test_bulk_outcomes import payload, upload


def test_owner_isolation_demo_guards_exports_and_template(campaign_browser, auth_app):
    owner = campaign_browser
    row = active(owner, auth_app)
    generate(owner, row)
    item = listed(owner, row)["items"][0]
    source = owner.request("GET", "/campaigns/" + row["id"] + "/exports/daily.csv?date=2030-01-10")
    assert source.status_code == 200
    records = list(csv.DictReader(io.StringIO(source.text)))
    assert len(records) == 3
    assert records[0]["attempt_id"] == item["id"] and records[0]["charge_minor"] == "0"
    assert records[0]["revision"] == "0" and records[0]["list_date"] == "2030-01-10"
    template = owner.request(
        "GET", "/campaigns/" + row["id"] + "/outcomes/template.csv?date=2030-01-10"
    )
    fields = csv.DictReader(io.StringIO(template.text))
    assert fields.fieldnames == ["attempt_id", "revision", "outcome", "occurred_on"]
    assert next(fields)["outcome"] == ""
    batch = upload(owner, row, payload([[item["id"], 0, "subscribed", "2030-01-10"]])).json()
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signup",
            {"email": "foreign-calling@example.com", "password": "long synthetic second password"},
        ).status_code
        == 201
    )
    other.bootstrap()
    base = "/campaigns/" + row["id"]
    for suffix in [
        "/daily-lists/2030-01-10",
        "/ledger",
        "/attempts/" + item["id"] + "/history",
        "/exports/daily.csv?date=2030-01-10",
        "/outcomes/template.csv?date=2030-01-10",
        "/outcomes/imports/" + batch["id"],
    ]:
        assert other.request("GET", base + suffix).status_code == 404
    assert generate(other, row).status_code == 404
    assert outcome(other, row, item, "subscribed").status_code == 404
    assert (
        upload(other, row, payload([[item["id"], 0, "subscribed", "2030-01-10"]])).status_code
        == 404
    )
    assert (
        command(
            other, base + "/outcomes/imports/" + batch["id"] + "/process", {"start_record": 2}
        ).status_code
        == 404
    )
    other.mutate("/auth/demo")
    other.bootstrap()
    assert generate(other, row).status_code == 403
    assert outcome(other, row, item, "subscribed").status_code == 403
    assert upload(other, row, b"not-a-csv").status_code == 403
    assert other.request("GET", base + "/daily-lists/2030-01-10").status_code == 403
    reconciliation(owner, row)


def test_missing_csrf_invalid_dates_and_reservation_constraints(campaign_browser, auth_app):
    import pytest
    from psycopg import connect
    from psycopg.errors import CheckViolation, UniqueViolation

    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    item = listed(browser, row)["items"][0]
    base = "/campaigns/" + row["id"]
    assert (
        browser.request(
            "PUT",
            base + "/attempts/" + item["id"] + "/outcome",
            json={"revision": 0, "outcome": "subscribed", "occurred_on": "2030-01-10"},
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 403
    )
    assert browser.request("GET", base + "/daily-lists/not-a-date").status_code == 422
    with pytest.raises(UniqueViolation):
        with connect(auth_app[1]) as db:
            db.execute(
                """INSERT INTO attempts(id,owner_id,campaign_id,list_id,lead_id,listed_on,slot,attempt_sequence,created_at,updated_at)
                          SELECT %s,owner_id,campaign_id,list_id,lead_id,listed_on,4,attempt_sequence,created_at,updated_at FROM attempts WHERE id=%s""",
                (uuid4(), item["id"]),
            )
    with pytest.raises(CheckViolation):
        with connect(auth_app[1]) as db:
            db.execute(
                "UPDATE campaigns SET reserved_minor=budget_minor+1 WHERE id=%s", (row["id"],)
            )
    reconciliation(browser, row)
