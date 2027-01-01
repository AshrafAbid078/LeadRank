from pathlib import Path

import pytest
from alembic import command as migration
from alembic.config import Config
from calling_helpers import active, generate, listed, outcome, reconciliation
from campaign_helpers import create
from psycopg import connect
from sqlalchemy.exc import DBAPIError


def test_additive_upgrade_and_downgrade_preserve_p6_campaign(campaign_browser, auth_app):
    browser = campaign_browser
    row = create(browser)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    migration.downgrade(config, "0002_campaigns")
    with connect(auth_app[1]) as db:
        assert (
            db.execute("SELECT name FROM campaigns WHERE id=%s", (row["id"],)).fetchone()[0]
            == row["name"]
        )
    migration.upgrade(config, "head")
    with connect(auth_app[1]) as db:
        assert (
            db.execute("SELECT activated_at FROM campaigns WHERE id=%s", (row["id"],)).fetchone()[0]
            is None
        )
    migration.downgrade(config, "0002_campaigns")
    migration.upgrade(config, "head")
    assert browser.request("GET", "/campaigns/" + row["id"]).status_code == 200


def test_account_deletion_cascades_all_calling_records(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    item = listed(browser, row)["items"][0]
    outcome(browser, row, item, "subscribed")
    reconciliation(browser, row)
    assert (
        browser.mutate(
            "/account",
            {"password": "long private test password", "confirmation": "DELETE"},
            "DELETE",
        ).status_code
        == 204
    )
    with connect(auth_app[1]) as db:
        for table in (
            "daily_lists",
            "attempts",
            "lead_call_state",
            "outcome_revisions",
            "budget_entries",
            "outcome_imports",
            "outcome_import_rows",
        ):
            assert db.execute("SELECT count(*) FROM " + table).fetchone()[0] == 0


def test_destructive_downgrade_rejects_existing_calling_history(campaign_browser, auth_app):
    browser = campaign_browser
    row = active(browser, auth_app)
    generate(browser, row)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    with pytest.raises(DBAPIError, match="Cannot downgrade calling history"):
        migration.downgrade(config, "0002_campaigns")
    assert len(listed(browser, row)["items"]) == 3
    assert reconciliation(browser, row)["campaign"]["reserved_minor"] == 6000
