import io
from datetime import timedelta

import pytest
from campaign_helpers import command, create, csv_bytes, upload
from fastapi import HTTPException
from psycopg import connect

from app.services.csv_io import parse_csv


def test_worked_exclusions_diagnostics_and_explicit_acceptance(campaign_browser, auth_app):
    browser = campaign_browser
    campaign = create(browser)

    def fixture(rows):
        rows = rows[:5]
        rows[2]["customer_id"] = rows[1]["customer_id"]
        rows[2]["job"] = "invalid"
        rows[3]["do_not_contact"] = "true"
        rows[4]["job"] = "invalid"
        for row in rows:
            row["private_extra_header"] = "discarded secret value"
        return rows

    response = upload(browser, campaign, csv_bytes(browser, fixture))
    assert response.status_code == 200
    row = response.json()
    preview = row["import_preview"]
    assert preview["counts"] == dict(total=5, eligible=1, duplicate=2, invalid=1, restricted=1)
    assert preview["warnings"] == ["Undeclared columns were discarded."]
    assert "discarded secret" not in response.text and "private_extra_header" not in response.text
    path = "/campaigns/" + row["id"] + "/imports/" + preview["id"]
    errors = browser.request("GET", path + "/errors?limit=2").json()
    assert len(errors["items"]) == 2 and errors["next_cursor"]
    assert all(
        set(item) == {"id", "record_number", "column_name", "code", "hint"}
        for item in errors["items"]
    )
    assert (
        command(
            browser,
            path + "/accept",
            {"counts": {**preview["counts"], "eligible": 2}},
            revision=row["revision"],
        ).status_code
        == 409
    )
    accepted = command(
        browser, path + "/accept", {"counts": preview["counts"]}, revision=row["revision"]
    )
    assert accepted.status_code == 200 and accepted.json()["state"] == "Validated"
    assert upload(browser, accepted.json()).status_code == 409
    with connect(auth_app[1]) as db:
        leads = db.execute("SELECT customer_id,features FROM leads").fetchall()
        assert len(leads) == 1 and leads[0][0] == "SAMPLE_0001"
        assert "private_extra_header" not in leads[0][1]


def test_replacement_revision_schema_and_expiry(campaign_browser, auth_app):
    browser = campaign_browser
    row = create(browser)
    old = upload(browser, row).json()
    new = upload(browser, old).json()
    old_path = "/campaigns/" + row["id"] + "/imports/" + old["import_preview"]["id"]
    assert browser.request("GET", old_path + "/errors").status_code == 404
    assert (
        command(
            browser,
            old_path + "/accept",
            {"counts": old["import_preview"]["counts"]},
            revision=new["revision"],
        ).status_code
        == 404
    )
    path = "/campaigns/" + row["id"] + "/imports/" + new["import_preview"]["id"]
    auth_app[0].state.model.version = "changed-synthetic-version"
    assert (
        command(
            browser,
            path + "/accept",
            {"counts": new["import_preview"]["counts"]},
            revision=new["revision"],
        ).status_code
        == 409
    )
    auth_app[2][0] += timedelta(minutes=31)
    browser.bootstrap()
    # Sign in again after idle expiry.
    browser.mutate(
        "/auth/signin",
        {"email": "campaign-owner@example.com", "password": "long private test password"},
    )
    browser.bootstrap()
    assert browser.request("GET", path + "/errors").status_code == 410
    listed = browser.request("GET", "/campaigns").json()["items"][0]
    assert listed["current_import_id"] is None
    current = browser.request("GET", "/campaigns/" + row["id"]).json()
    assert current["import_preview"] is None and current["revision"] == new["revision"] + 1
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM leads").fetchone()[0] == 0


@pytest.mark.parametrize(
    "data",
    [
        b"customer_id,previous\nA,0,unexpected\n",
        b"customer_id,customer_id,previous\nA,A,0\n",
        b'customer_id,previous\nA,"unclosed\n',
        b'customer_id,previous\nA,0"bad\n',
        b"customer_id,previous\nA,\xff\n",
        b"customer_id,previous\nA,0\x00\n",
        b"other,previous\nA,0\n",
    ],
)
def test_structural_errors_save_no_partial_rows(data):
    with pytest.raises(HTTPException) as error:
        parse_csv(io.BytesIO(data), ("previous",))
    assert error.value.status_code == 400


def test_normalization_logical_records_zero_eligible_and_row_boundary():
    parsed = parse_csv(
        io.BytesIO(
            b'\xef\xbb\xbfcustomer_id,previous,do_not_contact,extra\r\n A ,1.0,false,"two\nlines"\r\nB,1.2,false,x\r\nC,NaN,false,x\r\nD,0,,x\r\nA,0,true,x\r\n'
        ),
        ("previous",),
    )
    assert parsed.counts == dict(total=5, eligible=0, duplicate=2, invalid=3, restricted=0)
    assert {error[0] for error in parsed.errors} <= {2, 3, 4, 5, 6}
    payload = b"customer_id,previous\n" + b"".join(
        f"ID_{index},0\n".encode() for index in range(50000)
    )
    assert parse_csv(io.BytesIO(payload), ("previous",)).counts["eligible"] == 50000
    with pytest.raises(HTTPException) as error:
        parse_csv(io.BytesIO(payload + b"OVER,0\n"), ("previous",))
    assert error.value.status_code == 413


def test_exact_file_byte_limit_and_upload_media_type(campaign_browser):
    browser = campaign_browser
    campaign = create(browser)

    # File bytes and record count are independent boundaries.
    def padded(rows):
        return [
            {**rows[index % len(rows)], "customer_id": f"LIMIT_{index}", "extra": "x" * 99000}
            for index in range(100)
        ]

    payload = csv_bytes(browser, padded)
    extra = 10_000_000 - len(payload)
    assert 0 < extra < 10_000_000
    payload = payload.replace(b"x" * 99000, b"x" * (99000 + extra), 1)
    assert len(payload) == 10_000_000
    response = upload(browser, campaign, payload)
    assert response.status_code == 200, response.text
    row = response.json()
    assert row["import_preview"]["counts"]["eligible"] == 100
    assert upload(browser, row, payload + b" ").status_code == 413
    wrong = browser.request(
        "POST",
        "/campaigns/" + campaign["id"] + "/imports",
        files={"file": ("unsafe.exe", b"not a CSV", "application/octet-stream")},
        headers={
            "Origin": "http://test",
            "X-CSRF-Token": browser.csrf,
            "If-Match": str(row["revision"]),
        },
    )
    assert wrong.status_code == 415
