from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command as migration
from alembic.config import Config
from calling_helpers import active, advance, current, generate, listed, outcome, second_client
from campaign_helpers import command, create, validated
from conftest import Browser
from psycopg import connect
from psycopg.errors import ForeignKeyViolation
from sqlalchemy.exc import DBAPIError

from app.domain.estimates import forecast

INPUTS = dict(
    budget_minor=10000,
    cost_per_call_minor=2000,
    daily_capacity=2,
    duration_days=2,
    value_per_subscription_minor=15000,
)


def test_corrected_final_hold_is_observed_and_superseded_positive_is_not(
    campaign_browser, auth_app
):
    browser = campaign_browser
    row = active(browser, auth_app, count=1, daily_capacity=1, budget_minor=100000)
    base = "/campaigns/" + row["id"]
    assert generate(browser, row).status_code == 201
    first = listed(browser, row)["items"][0]
    assert outcome(browser, row, first, "no_response").status_code == 200
    advance(browser, auth_app, days=2)
    assert generate(browser, row).status_code == 201
    assert outcome(browser, row, first, "subscribed", revision=1).status_code == 200
    data = browser.request("GET", base + "/estimates").json()
    assert (
        data["observed_subscriptions"],
        data["pending_customers"],
        data["final_customers_with_holds"],
    ) == (1, 0, 1)
    assert outcome(browser, row, first, "no_response", revision=2).status_code == 200
    data = browser.request("GET", base + "/estimates").json()
    assert (
        data["observed_subscriptions"],
        data["pending_customers"],
        data["final_customers_with_holds"],
    ) == (0, 1, 0)


@pytest.mark.parametrize(
    "settings", [{"max_attempts": 1}, {"duration_days": 2}, {"budget_minor": 2000}]
)
def test_exhausted_out_of_window_or_unaffordable_retry_is_not_pending(
    campaign_browser, auth_app, settings
):
    browser = campaign_browser
    row = active(browser, auth_app, count=1, daily_capacity=1, **settings)
    assert generate(browser, row).status_code == 201
    item = listed(browser, row)["items"][0]
    assert outcome(browser, row, item, "no_response").status_code == 200
    data = browser.request("GET", "/campaigns/" + row["id"] + "/estimates").json()
    assert data["exhausted_or_blocked_unlabeled_customers"] == 1
    assert data["pending_customers"] == 0
    assert Decimal(data["expected_pending_subscriptions"]) == 0


def scored(browser):
    row = validated(browser)
    response = command(browser, "/campaigns/" + row["id"] + "/score", {}, revision=row["revision"])
    assert response.status_code == 200
    return response.json()


def simulate(browser, row, inputs=None):
    return command(
        browser, "/campaigns/" + row["id"] + "/simulate", {"scenarios": inputs or [INPUTS]}
    )


def saved_body(row, **changes):
    return dict(
        name="Synthetic saved plan",
        inputs=INPUTS,
        model_version=row["model_version"],
        ranking_revision=row["revision"],
        **changes,
    )


def test_hand_worked_forecast_precision_rounding_and_large_aggregates():
    result = forecast([0.4, 0.3, 0.2, 0.1, 0.05, 0.01], INPUTS)
    assert result == dict(
        eligible_customers=6,
        reachable_customers=4,
        expected_subscriptions="1.0",
        calling_cost_minor="8000",
        gross_value_minor="15000",
        net_value_minor="7000",
        unused_budget_minor="2000",
    )
    assert forecast([0.1], {**INPUTS, "budget_minor": 0})["expected_subscriptions"] == "0"
    assert forecast([0.00005], INPUTS)["gross_value_minor"] == "1"
    huge = forecast([1.0, 1.0], {**INPUTS, "value_per_subscription_minor": 9007199254740991})
    assert huge["gross_value_minor"] == "18014398509481982"
    for p in [float("nan"), float("inf"), -0.1, 1.1]:
        with pytest.raises(ValueError):
            forecast([p], INPUTS)


def test_compare_save_replay_reload_after_source_purge(campaign_browser, auth_app):
    browser = campaign_browser
    row = scored(browser)
    path = "/campaigns/" + row["id"]
    before = browser.request("GET", path).json()
    response = simulate(browser, row, [INPUTS, {**INPUTS, "daily_capacity": 1}])
    assert response.status_code == 200, response.text
    comparison = response.json()
    assert [item["results"]["reachable_customers"] for item in comparison["items"]] == [4, 2]
    assert browser.request("GET", path).json() == before
    key = str(uuid4())
    saved = command(browser, path + "/scenarios", saved_body(row), key=key)
    assert saved.status_code == 201, saved.text
    replay = command(browser, path + "/scenarios", saved_body(row), key=key)
    assert replay.json() == saved.json()
    snapshot = saved.json()
    assert snapshot["results"] == comparison["items"][0]["results"]
    assert (
        "customer_id" not in saved.text
        and "features" not in saved.text
        and "lead_id" not in saved.text
    )
    assert (
        command(
            browser, path + "/scenarios", {**saved_body(row), "name": "Changed"}, key=key
        ).status_code
        == 409
    )
    assert (
        command(
            browser, path + "/scenarios", {**saved_body(row), "ranking_revision": 0}
        ).status_code
        == 409
    )
    assert (
        command(
            browser, path + "/scenarios", {**saved_body(row), "model_version": "missing"}
        ).status_code
        == 409
    )
    # Purge customer-linked source rows without touching the aggregate snapshot.
    with connect(auth_app[1]) as db:
        db.execute("DELETE FROM leads WHERE campaign_id=%s", (row["id"],))
    assert browser.request("GET", "/scenarios/" + snapshot["id"]).json() == snapshot
    assert simulate(browser, row).status_code == 409
    assert (
        command(
            browser, path, {"confirmation": "DELETE"}, revision=row["revision"], method="DELETE"
        ).status_code
        == 204
    )
    retained = browser.request("GET", "/scenarios/" + snapshot["id"])
    assert retained.status_code == 200 and retained.json()["campaign_id"] is None
    assert retained.json()["results"] == snapshot["results"]
    assert browser.request("GET", "/scenarios").json()["items"][0]["id"] == snapshot["id"]
    assert command(browser, "/scenarios/" + snapshot["id"], method="DELETE").status_code == 204
    assert browser.request("GET", "/scenarios/" + snapshot["id"]).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"cost_per_call_minor": 0},
        {"budget_minor": -1},
        {"duration_days": 0},
        {"daily_capacity": True},
        {"budget_minor": 1.5},
        {"extra": 1},
        {"value_per_subscription_minor": 9007199254740992},
    ],
)
def test_simulation_rejects_bad_inputs(campaign_browser, changes):
    row = create(campaign_browser)
    assert simulate(campaign_browser, row, [{**INPUTS, **changes}]).status_code == 422


def test_explanation_reconstruction_wrong_version_and_tampering(campaign_browser, auth_app):
    browser = campaign_browser
    row = scored(browser)
    base = "/campaigns/" + row["id"]
    ranking = browser.request("GET", base + "/ranking").json()["items"]
    lead = ranking[0]
    path = base + "/leads/" + lead["lead_id"]
    data = browser.request("GET", path).json()
    explanation = data["explanation"]
    assert explanation["available"] and explanation["units"] == "raw_log_odds"
    assert explanation["base_value"] == pytest.approx(-2)
    assert explanation["contributions"]["previous"] == pytest.approx(2)
    assert explanation["raw_score"] == pytest.approx(0)
    assert explanation["base_value"] + sum(explanation["contributions"].values()) == pytest.approx(
        lead["raw_score"], abs=1e-10
    )
    assert browser.request("GET", path + "/explanation").json() == data
    auth_app[0].state.model.version = "other-version"
    unavailable = browser.request("GET", path).json()
    assert (
        unavailable["probability"] == data["probability"]
        and not unavailable["explanation"]["available"]
    )
    auth_app[0].state.model.version = lead["model_version"]
    with connect(auth_app[1]) as db:
        db.execute(
            "UPDATE predictions SET raw_score=raw_score+1 WHERE lead_id=%s", (lead["lead_id"],)
        )
    assert not browser.request("GET", path).json()["explanation"]["available"]
    assert browser.request("GET", base + "/leads/" + str(uuid4())).status_code == 404


def test_scenario_and_lead_ownership_demo_csrf_and_pagination(campaign_browser, auth_app):
    owner = campaign_browser
    row = scored(owner)
    base = "/campaigns/" + row["id"]
    lead = owner.request("GET", base + "/ranking").json()["items"][0]["lead_id"]
    snapshots = [
        command(owner, base + "/scenarios", {**saved_body(row), "name": str(i)}).json()
        for i in range(3)
    ]
    first = owner.request("GET", "/scenarios?limit=1")
    assert first.status_code == 200 and first.headers["cache-control"] == "no-store"
    cursor = first.json()["next_cursor"]
    second = owner.request("GET", "/scenarios?limit=1&cursor=" + cursor).json()
    assert second["items"][0]["id"] != first.json()["items"][0]["id"]
    assert owner.request("GET", "/scenarios?cursor=broken").status_code == 400
    assert (
        owner.request("POST", base + "/simulate", json={"scenarios": [INPUTS]}).status_code == 403
    )
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signup",
            {"email": "scenario-other@example.com", "password": "long other scenario password"},
        ).status_code
        == 201
    )
    other.bootstrap()
    for suffix in ["/leads/" + lead, "/leads/" + lead + "/explanation", "/estimates"]:
        assert other.request("GET", base + suffix).status_code == 404
    assert simulate(other, row).status_code == 404
    assert command(other, base + "/scenarios", saved_body(row)).status_code == 404
    for item in snapshots:
        assert other.request("GET", "/scenarios/" + item["id"]).status_code == 404
        assert command(other, "/scenarios/" + item["id"], method="DELETE").status_code == 404
    assert other.request("GET", "/scenarios?cursor=" + cursor).status_code == 400
    assert other.request("GET", "/scenarios").json()["items"] == []
    foreign = create(other)
    with connect(auth_app[1]) as db:
        foreign_owner = db.execute(
            "SELECT owner_id FROM campaigns WHERE id=%s", (foreign["id"],)
        ).fetchone()[0]
    with pytest.raises(ForeignKeyViolation):
        with connect(auth_app[1]) as db:
            db.execute(
                "UPDATE scenarios SET campaign_id=%s WHERE id=%s",
                (foreign["id"], snapshots[0]["id"]),
            )
    assert foreign_owner
    assert other.mutate("/auth/demo").status_code == 200
    other.bootstrap()
    demo = other.request("GET", "/campaigns").json()["items"][0]
    assert simulate(other, demo).status_code == 200
    demo_base = "/campaigns/" + demo["id"]
    demo_lead = other.request("GET", demo_base + "/ranking").json()["items"][0]["lead_id"]
    assert other.request("GET", demo_base + "/leads/" + demo_lead).json()["explanation"][
        "available"
    ]
    assert command(other, demo_base + "/scenarios", saved_body(demo)).status_code == 403
    assert other.request("GET", "/scenarios").status_code == 403


def test_concurrent_save_is_once_and_account_deletion_cascades(campaign_browser, auth_app):
    browser = campaign_browser
    row = scored(browser)
    key = str(uuid4())
    second = second_client(auth_app)

    def save(client):
        return command(client, "/campaigns/" + row["id"] + "/scenarios", saved_body(row), key=key)

    with ThreadPoolExecutor(2) as executor:
        results = list(executor.map(save, [browser, second]))
    assert [response.status_code for response in results] == [201, 201], [
        (response.status_code, response.text) for response in results
    ]
    assert results[0].json() == results[1].json()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    with pytest.raises(DBAPIError, match="Preserve saved scenarios"):
        migration.downgrade(config, "0003_calling")
    assert (
        browser.mutate(
            "/account",
            {"password": "long private test password", "confirmation": "DELETE"},
            "DELETE",
        ).status_code
        == 204
    )
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM scenarios").fetchone()[0] == 0


def test_active_populations_unique_retries_releases_and_final_conflict(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app, count=6, daily_capacity=3, budget_minor=100000)
    base = "/campaigns/" + row["id"]
    assert generate(browser, row).status_code == 201
    items = listed(browser, row)["items"]
    assert outcome(browser, row, items[0], "subscribed").status_code == 200
    assert outcome(browser, row, items[1], "no_response").status_code == 200
    assert outcome(browser, row, items[2], "not_contacted").status_code == 200
    data = browser.request("GET", base + "/estimates").json()
    assert (
        data["observed_subscriptions"],
        data["pending_customers"],
        data["released_uncontacted_customers"],
        data["unlisted_customers"],
    ) == (1, 1, 1, 3)
    with connect(auth_app[1]) as db:
        p = db.execute(
            "SELECT probability FROM predictions WHERE lead_id=%s", (items[1]["lead_id"],)
        ).fetchone()[0]
    assert Decimal(data["expected_pending_subscriptions"]) == Decimal(str(p))
    assert data["unlisted_forecast"]["reachable_customers"] == 3
    advance(browser, auth_app, days=2)
    assert generate(browser, row).status_code == 201
    later = listed(browser, row, "2030-01-12")["items"]
    retry = next(item for item in later if item["lead_id"] == items[1]["lead_id"])
    assert outcome(browser, row, retry, "not_subscribed").status_code == 200
    assert outcome(browser, row, items[1], "subscribed", revision=1).status_code == 200
    data = browser.request("GET", base + "/estimates").json()
    assert data["observed_subscriptions"] == 2 and data["conflicting_final_customers"] == 1
    assert data["observed_negative_customers"] == 0
    assert data["pending_customers"] == 2
    partition = sum(
        data[key]
        for key in [
            "observed_subscriptions",
            "observed_negative_customers",
            "pending_customers",
            "released_uncontacted_customers",
            "unlisted_customers",
            "exhausted_or_blocked_unlabeled_customers",
        ]
    )
    assert partition == 6
    # Ending the campaign stops feasible retries, but does not drop unresolved holds.
    advance(browser, auth_app, days=4)
    expired = browser.request("GET", base + "/estimates").json()
    assert expired["campaign_state"] == "Completed" and expired["pending_customers"] == 2
    assert expired["unlisted_forecast"]["reachable_customers"] == 0
    assert current(browser, row)["state"] == "Completed"
