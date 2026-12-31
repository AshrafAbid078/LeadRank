from uuid import uuid4

import pytest
from campaign_helpers import SETTINGS, command, create, csv_bytes, upload
from conftest import Browser
from psycopg import connect
from psycopg.errors import ForeignKeyViolation
from psycopg.types.json import Jsonb


def test_foreign_campaign_operations_and_composite_keys(campaign_browser, auth_app):
    owner = campaign_browser
    own = create(owner)
    previewed = upload(owner, own).json()
    preview = previewed["import_preview"]
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signup",
            {"email": "second-owner@example.com", "password": "long second owner password"},
        ).status_code
        == 201
    )
    other.bootstrap()
    foreign_path = "/campaigns/" + own["id"]
    assert other.request("GET", foreign_path).status_code == 404
    assert other.request("GET", foreign_path + "/ranking").status_code == 404
    assert other.request("GET", foreign_path + "/exports/ranking.csv").status_code == 404
    assert (
        other.request("GET", foreign_path + "/imports/" + preview["id"] + "/errors").status_code
        == 404
    )
    for suffix, body, method in [
        ("", {"name": "stolen"}, "PATCH"),
        ("", {"confirmation": "DELETE"}, "DELETE"),
        ("/duplicate", {}, "POST"),
        ("/transitions", {"target": "Archived"}, "POST"),
        ("/score", {}, "POST"),
        ("/imports/" + preview["id"] + "/accept", {"counts": preview["counts"]}, "POST"),
    ]:
        assert (
            command(
                other, foreign_path + suffix, body, method=method, revision=previewed["revision"]
            ).status_code
            == 404
        )
    assert upload(other, previewed, csv_bytes(owner)).status_code == 404
    assert other.request("GET", "/campaigns").json()["items"] == []
    foreign = create(other)
    with connect(auth_app[1]) as db:
        actor = db.execute(
            "SELECT owner_id FROM campaigns WHERE id=%s", (foreign["id"],)
        ).fetchone()[0]
    with pytest.raises(ForeignKeyViolation):
        with connect(auth_app[1]) as db:
            db.execute(
                "INSERT INTO leads(id,owner_id,campaign_id,import_id,customer_id,features) VALUES (%s,%s,%s,%s,%s,%s)",
                (uuid4(), actor, foreign["id"], preview["id"], "FORGED", Jsonb({})),
            )
    other.mutate("/auth/demo")
    other.bootstrap()
    assert other.request("GET", foreign_path).status_code == 404
    assert upload(other, previewed, csv_bytes(owner)).status_code == 403
    assert command(other, "/campaigns", SETTINGS).status_code == 403


def test_missing_csrf_and_stale_mutations(campaign_browser):
    browser = campaign_browser
    row = create(browser)
    assert (
        browser.request(
            "POST", "/campaigns", json=SETTINGS, headers={"Idempotency-Key": str(uuid4())}
        ).status_code
        == 403
    )
    assert (
        command(
            browser,
            "/campaigns/" + row["id"],
            {"owner_id": str(uuid4())},
            method="PATCH",
            revision=0,
        ).status_code
        == 422
    )
    assert (
        command(
            browser, "/campaigns/" + row["id"] + "/transitions", {"target": "Active"}, revision=0
        ).status_code
        == 422
    )
