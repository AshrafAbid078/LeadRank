import csv
import io
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from campaign_helpers import command, create, csv_bytes, validated
from conftest import Browser
from psycopg import connect

from app.services import scoring


def test_raw_order_ties_calibrated_ties_pagination_and_export(campaign_browser, auth_app):
    browser = campaign_browser

    def fixture(rows):
        rows = rows[:4]
        for row, identity, previous in zip(rows, ["b", "A", "a", "B"], [0, 0, 1, 0], strict=True):
            row["customer_id"] = identity
            row["previous"] = str(previous)
        return rows

    row = validated(browser, payload=csv_bytes(browser, fixture))
    auth_app[0].state.model.specification["calibration"] = {"slope": 0, "intercept": 0}
    path = "/campaigns/" + row["id"]
    key = str(uuid4())
    scored = command(browser, path + "/score", {}, revision=row["revision"], key=key)
    assert scored.status_code == 200, scored.text
    replay = command(browser, path + "/score", {}, revision=row["revision"], key=key)
    assert replay.status_code == 200 and replay.json() == scored.json()
    assert command(browser, path + "/score", {}, revision=row["revision"]).status_code == 409
    first = browser.request("GET", path + "/ranking?limit=2").json()
    second = browser.request("GET", path + "/ranking?limit=2&cursor=" + first["next_cursor"]).json()
    ranked = first["items"] + second["items"]
    assert [item["customer_id"] for item in ranked] == ["a", "A", "B", "b"]
    assert [item["rank"] for item in ranked] == [1, 2, 3, 4]
    assert {item["probability"] for item in ranked} == {0.5}
    assert (
        browser.request(
            "GET", path + "/ranking?customer_id=A&cursor=" + first["next_cursor"]
        ).status_code
        == 400
    )
    assert (
        browser.request("GET", path + "/ranking?customer_id=A").json()["items"][0]["customer_id"]
        == "A"
    )
    exported = browser.request("GET", path + "/exports/ranking.csv")
    assert exported.status_code == 200 and "no-store" in exported.headers["cache-control"]
    records = list(csv.DictReader(io.StringIO(exported.text)))
    assert [item["customer_id"] for item in records] == ["a", "A", "B", "b"]
    assert [float(item["raw_score"]) for item in records] == [item["raw_score"] for item in ranked]
    assert records[0]["raw_score"].startswith("-")  # Numeric cells stay numeric.
    draft = command(
        browser, path + "/transitions", {"target": "Draft"}, revision=scored.json()["revision"]
    )
    assert draft.status_code == 200 and draft.json()["model_version"] is None
    assert (
        browser.request("GET", path + "/ranking?cursor=" + first["next_cursor"]).status_code == 409
    )
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM leads").fetchone()[0] == 0


def test_nonfinite_scoring_preserves_validated_import(campaign_browser, auth_app, monkeypatch):
    browser = campaign_browser
    row = validated(browser)
    monkeypatch.setattr(
        auth_app[0].state.model,
        "score",
        lambda rows: ([float("nan")] * len(rows), [0.5] * len(rows)),
    )
    path = "/campaigns/" + row["id"]
    assert command(browser, path + "/score", {}, revision=row["revision"]).status_code == 503
    assert browser.request("GET", path).json()["state"] == "Validated"
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM leads").fetchone()[0] == 20


def test_return_to_draft_racing_score_cannot_publish_stale_results(
    campaign_browser, auth_app, monkeypatch
):
    browser = campaign_browser
    row = validated(browser)
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signin",
            {"email": "campaign-owner@example.com", "password": "long private test password"},
        ).status_code
        == 200
    )
    other.bootstrap()
    started, proceed = Event(), Event()
    original = scoring.compute

    def delayed(model, leads):
        started.set()
        assert proceed.wait(10)
        return original(model, leads)

    monkeypatch.setattr(scoring, "compute", delayed)
    path = "/campaigns/" + row["id"]
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(command, browser, path + "/score", {}, revision=row["revision"])
        assert started.wait(10)
        try:
            returned = command(
                other, path + "/transitions", {"target": "Draft"}, revision=row["revision"]
            )
            assert returned.status_code == 200
        finally:
            proceed.set()
        assert future.result(timeout=10).status_code == 409
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == 0


def test_upload_and_score_limits_and_demo_sample(campaign_browser, auth_app):
    browser = campaign_browser
    row = create(browser)
    for _ in range(10):
        # Invalid CSV still consumes the protected upload budget.
        from campaign_helpers import upload

        assert upload(browser, row, b"invalid").status_code == 400
    assert upload(browser, row).status_code == 429
    path = "/campaigns/" + row["id"]
    for _ in range(5):
        assert command(browser, path + "/score", {}, revision=0).status_code == 409
    assert command(browser, path + "/score", {}, revision=0).status_code == 429
    browser.mutate("/auth/demo")
    browser.bootstrap()
    demo = browser.request("GET", "/campaigns").json()["items"][0]
    assert demo["demo"] is True and demo["state"] == "Scored"
    assert (
        len(browser.request("GET", "/campaigns/" + demo["id"] + "/ranking").json()["items"]) == 20
    )
    assert command(browser, "/campaigns", {}).status_code in {403, 422}
    assert (
        command(browser, "/campaigns/" + demo["id"] + "/score", {}, revision=0).status_code == 403
    )
