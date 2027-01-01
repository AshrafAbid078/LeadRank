import csv
import hashlib
import io
import json
import re
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command as migration
from alembic.config import Config
from calling_helpers import active, advance, generate, listed, outcome
from campaign_helpers import command, create, csv_bytes, validated
from conftest import Browser
from psycopg import connect
from psycopg.errors import ForeignKeyViolation
from pypdf import PdfReader
from sqlalchemy.exc import DBAPIError

from app.services import monitoring, samples
from app.services.report_documents import as_csv, as_pdf, entries
from leadrank_model.monitoring import histogram, labeled_rates, variation


@pytest.fixture
def analytics_browser(campaign_browser, auth_app, tmp_path):
    auth_app[0].state.settings.model_directory = tmp_path / "model"
    return campaign_browser


def scored(browser, payload=None):
    row = validated(browser, payload=payload)
    response = command(browser, "/campaigns/" + row["id"] + "/score", {}, revision=row["revision"])
    assert response.status_code == 200, response.text
    return response.json()


def test_histograms_tv_and_zero_denominators():
    assert variation({"a": 3, "b": 1}, {"a": 1, "b": 3}) == 0.5
    assert variation({}, {"a": 1}) is None
    assert variation({"a": 1}, {}) is None
    bins = histogram([-1, 0, 1, 2, 999, None], "pdays", [0, 1, 1, 2])
    assert bins == {
        "bin_0": 1,
        "bin_1": 1,
        "bin_2": 1,
        "bin_3": 1,
        "__missing__": 1,
        "__never_contacted__": 1,
    }
    category = histogram(["unknown", "", None, "UNSEEN"], "job")
    assert category["unknown"] == 1 and category["__missing__"] == 2 and category["__unseen__"] == 1
    assert labeled_rates(2, 3, 10)["coverage"] == 0.5
    assert labeled_rates(2, 3, 10)["observed_conversion"] == 0.4
    assert labeled_rates(0, 0, 0)["coverage"] is None
    assert labeled_rates(0, 0, 10)["observed_conversion"] is None


def test_drift_thresholds_are_only_review_prompts_with_minimum_support(
    analytics_browser, auth_app, tmp_path
):
    model = auth_app[0].state.model
    features = [row["features"] for row in samples.rows(model, 100)]
    scores = model.score(features)[0]
    quality = {
        "rows_examined": 200,
        "fields": {field: {"missing": 0, "unknown": 0, "unseen": 0} for field in model.fields},
    }
    quality["fields"]["job"].update(missing=40, unknown=20)
    result = monitoring.measure(tmp_path / "model", model, model.version, features, scores, quality)
    job = next(item for item in result["features"] if item["field"] == "job")
    assert job["total_variation"] == 1 and job["review_suggested"] is True
    assert (
        job["input_quality"]["missing_change"] == 0.2
        and job["input_quality"]["review_suggested"] is True
    )
    small = monitoring.measure(
        tmp_path / "model", model, model.version, features[:99], scores[:99], quality
    )
    assert all(item["review_suggested"] is None for item in small["features"])
    assert not monitoring.measure(tmp_path / "model", model, model.version, [], [], None)[
        "available"
    ]


def test_historical_conflict_uses_the_same_owner_decision_in_dashboard_and_reports(
    analytics_browser, auth_app
):
    browser = analytics_browser
    row = active(browser, auth_app, count=1, daily_capacity=1, budget_minor=100000)
    assert generate(browser, row).status_code == 201
    first = listed(browser, row)["items"][0]
    assert outcome(browser, row, first, "no_response").status_code == 200
    advance(browser, auth_app, days=2)
    assert generate(browser, row).status_code == 201
    later = listed(browser, row, "2030-01-12")["items"][0]
    assert outcome(browser, row, later, "not_subscribed").status_code == 200
    assert outcome(browser, row, first, "subscribed", revision=1).status_code == 200
    report = browser.request("GET", "/campaigns/" + row["id"] + "/monitoring").json()
    dashboard = browser.request("GET", "/dashboard").json()
    for data in [report, dashboard]:
        assert data["rates"]["subscribed"] == 1 and data["rates"]["not_subscribed"] == 0
        assert data["rates"]["final_customers"] == 1 and data["rates"]["observed_conversion"] == 1
    assert (
        report["population"]["conflicting_final_customers"]
        == dashboard["conflicting_final_customers"]
        == 1
    )


def test_report_pagination_and_legacy_p8_schema_upgrade(analytics_browser, auth_app):
    browser = analytics_browser
    row = scored(browser)
    base = "/campaigns/" + row["id"]
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    migration.downgrade(config, "0004_scenarios")
    migration.upgrade(config, "head")
    legacy = browser.request("GET", base + "/monitoring")
    assert legacy.status_code == 200 and legacy.json()["monitoring"]["available"]
    assert not legacy.json()["monitoring"]["features"][0]["input_quality"]["available"]
    for _ in range(3):
        assert command(browser, base + "/reports", {}).status_code == 201
    first = browser.request("GET", base + "/reports?limit=1").json()
    second = browser.request("GET", base + "/reports?limit=1&after=" + first["next_after"]).json()
    assert len(first["items"]) == 1 and first["items"][0]["id"] != second["items"][0]["id"]
    another = scored(browser)
    assert (
        browser.request(
            "GET", "/campaigns/" + another["id"] + "/reports?after=" + first["next_after"]
        ).status_code
        == 400
    )
    assert browser.request("GET", base + "/reports?after=broken").status_code == 400
    # Historical aggregate reports remain readable after returning the source to Draft.
    saved_id = first["items"][0]["id"]
    assert (
        command(
            browser, base + "/transitions", {"target": "Draft"}, revision=row["revision"]
        ).status_code
        == 200
    )
    assert browser.request("GET", base + "/reports/" + saved_id).status_code == 200
    assert browser.request("GET", base + "/monitoring").status_code == 409


def test_ten_customers_fourteen_assignments_and_immutable_exports(analytics_browser, auth_app):
    browser = analytics_browser
    row = active(
        browser,
        auth_app,
        count=10,
        daily_capacity=10,
        budget_minor=100000,
        value_per_subscription_minor=15000,
    )
    path = "/campaigns/" + row["id"]
    assert generate(browser, row).status_code == 201
    first = listed(browser, row)["items"]
    for index, code in enumerate(["subscribed"] * 2 + ["not_subscribed"] * 3 + ["no_response"] * 4):
        assert outcome(browser, row, first[index], code).status_code == 200
    advance(browser, auth_app, days=2)
    assert generate(browser, row).status_code == 201
    second = listed(browser, row, "2030-01-12")["items"]
    assert len(second) == 4
    for item in second:
        assert outcome(browser, row, item, "no_response").status_code == 200
    live = browser.request("GET", path + "/monitoring")
    assert live.status_code == 200, live.text
    report = live.json()
    assert report["rates"]["listed_customers"] == 10
    assert report["rates"]["final_customers"] == 5
    assert report["rates"]["coverage"] == 0.5 and report["rates"]["observed_conversion"] == 0.4
    with connect(auth_app[1]) as db:
        assert (
            db.execute(
                "SELECT count(*) FROM attempts WHERE campaign_id=%s", (row["id"],)
            ).fetchone()[0]
            == 14
        )
        assert db.execute("SELECT count(*) FROM monitoring_snapshots").fetchone()[0] == 1
    assert report["monitoring"]["available"]
    for item in [*report["monitoring"]["features"], report["monitoring"]["prediction"]]:
        assert sum(bin["current_count"] for bin in item["bins"]) == 10
        assert sum(bin["reference_count"] for bin in item["bins"]) == 4
        assert item["review_suggested"] is None
    inputs = report["forecast"]["inputs"]
    simulated = command(browser, path + "/simulate", {"scenarios": [inputs]}).json()
    assert simulated["items"][0]["results"] == report["forecast"]["results"]
    key = str(uuid4())
    pinned = command(browser, path + "/reports", {}, key=key)
    assert pinned.status_code == 201, pinned.text
    saved = pinned.json()
    assert command(browser, path + "/reports", {}, key=key).json() == saved
    assert (
        "LEAD_" not in pinned.text
        and "customer_id" not in pinned.text
        and "lead_id" not in pinned.text
    )
    assert outcome(browser, row, first[0], "not_subscribed", revision=1).status_code == 200
    latest = browser.request("GET", path + "/monitoring").json()
    assert latest["rates"]["subscribed"] == 1
    assert browser.request("GET", path + "/reports/" + saved["report_id"]).json() == saved
    csv_export = browser.request(
        "GET", path + "/exports/report.csv?report_id=" + saved["report_id"]
    )
    pdf = browser.request("GET", path + "/exports/report.pdf?report_id=" + saved["report_id"])
    assert csv_export.status_code == pdf.status_code == 200
    assert (
        csv_export.headers["x-leadrank-report-id"]
        == pdf.headers["x-leadrank-report-id"]
        == saved["report_id"]
    )
    values = dict(list(csv.reader(io.StringIO(csv_export.text)))[1:])
    assert values["rates.subscribed"] == "2" and values["rates.observed_conversion"] == "0.4"
    assert (
        values["forecast.results.net_value_minor"]
        == saved["forecast"]["results"]["net_value_minor"]
    )
    assert values["report_id"] == saved["report_id"]
    assert pdf.content.startswith(b"%PDF-1.4") and pdf.content.rstrip().endswith(b"%%EOF")
    assert b"rates.observed_conversion = 0.4" in pdf.content
    parsed_pdf = PdfReader(io.BytesIO(pdf.content), strict=True)
    extracted = " ".join(" ".join(page.extract_text().split()) for page in parsed_pdf.pages)
    assert "rates.observed_conversion = 0.4" in extracted
    assert "report_id = " + saved["report_id"] in extracted
    assert not parsed_pdf.is_encrypted
    # Validate object offsets through the actual cross-reference table.
    xref = int(re.search(rb"startxref\n([0-9]+)", pdf.content).group(1))
    assert pdf.content[xref : xref + 4] == b"xref"
    for index, match in enumerate(re.findall(rb"([0-9]{10}) 00000 n", pdf.content), 1):
        assert pdf.content[int(match) :].startswith(f"{index} 0 obj".encode())
    dash = browser.request("GET", "/dashboard").json()
    assert dash["rates"]["subscribed"] == 1 and dash["rates"]["final_customers"] == 5
    assert dash["rates"]["coverage"] == latest["rates"]["coverage"]
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    with pytest.raises(DBAPIError, match="Preserve report snapshots"):
        migration.downgrade(config, "0004_scenarios")


def test_pre_exclusion_quality_and_legacy_null(analytics_browser, auth_app):
    browser = analytics_browser

    def dirty(source):
        rows = source[:5]
        rows[0]["customer_id"] = rows[4]["customer_id"] = "REPEATED"
        rows[0]["job"] = rows[4]["job"] = "unknown"
        rows[1]["job"] = ""
        rows[2]["job"] = "unseen-role"
        return rows

    row = scored(browser, csv_bytes(browser, dirty))
    response = browser.request("GET", "/campaigns/" + row["id"] + "/monitoring")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["import_counts"] == dict(total=5, eligible=1, duplicate=2, invalid=2, restricted=0)
    quality = next(item for item in data["monitoring"]["features"] if item["field"] == "job")[
        "input_quality"
    ]
    assert (
        quality["rows_examined"],
        quality["missing"],
        quality["unknown"],
        quality["unseen"],
    ) == (5, 1, 2, 1)
    assert quality["unknown_rate"] == 0.4 and quality["missing_rate"] == 0.2
    with connect(auth_app[1]) as db:
        db.execute("UPDATE imports SET quality=NULL WHERE campaign_id=%s", (row["id"],))
        db.execute("DELETE FROM monitoring_snapshots WHERE campaign_id=%s", (row["id"],))
    legacy = browser.request("GET", "/campaigns/" + row["id"] + "/monitoring").json()
    assert legacy["monitoring"]["available"]
    assert all(not item["input_quality"]["available"] for item in legacy["monitoring"]["features"])


def test_reference_tampering_version_and_empty_read_recovery(analytics_browser, auth_app, tmp_path):
    browser = analytics_browser
    row = scored(browser)
    path = "/campaigns/" + row["id"] + "/monitoring"
    initial = browser.request("GET", path).json()
    directory = tmp_path / "model"
    original = (directory / "monitoring-reference-v1.json").read_bytes()
    (directory / "monitoring-reference-v1.json").write_bytes(original + b" ")
    assert not browser.request("GET", path).json()["monitoring"]["available"]
    (directory / "monitoring-reference-v1.json").write_bytes(original)
    auth_app[0].state.model.version = "another"
    assert not browser.request("GET", path).json()["monitoring"]["available"]
    auth_app[0].state.model.version = row["model_version"]
    changed = json.loads(original)
    changed["features"]["job"]["missing"] = 1
    payload = json.dumps(changed).encode()
    (directory / "monitoring-reference-v1.json").write_bytes(payload)
    manifest = json.loads((directory / "monitoring-manifest.json").read_bytes())
    manifest["files"]["monitoring-reference-v1.json"] = hashlib.sha256(payload).hexdigest()
    (directory / "monitoring-manifest.json").write_text(json.dumps(manifest))
    assert "changed since scoring" in browser.request("GET", path).json()["monitoring"]["reason"]
    assert initial["monitoring"]["reference_digest"] != hashlib.sha256(payload).hexdigest()


def test_owner_isolation_demo_documents_and_private_exports(analytics_browser, auth_app):
    owner = analytics_browser
    row = scored(owner)
    base = "/campaigns/" + row["id"]
    saved = command(owner, base + "/reports", {}).json()
    identity = saved["report_id"]
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signup",
            {"email": "other-analytics@example.com", "password": "long analytics test password"},
        ).status_code
        == 201
    )
    other.bootstrap()
    assert other.request("GET", "/dashboard").json()["campaigns"] == 0
    for suffix in [
        "/monitoring",
        "/reports",
        "/reports/" + identity,
        "/exports/report.csv?report_id=" + identity,
        "/exports/report.pdf?report_id=" + identity,
    ]:
        assert other.request("GET", base + suffix).status_code == 404
    assert command(other, base + "/reports", {}).status_code == 404
    assert owner.request("POST", base + "/reports", json={}).status_code == 403
    foreign = create(other)
    with pytest.raises(ForeignKeyViolation):
        with connect(auth_app[1]) as db:
            db.execute(
                "UPDATE report_snapshots SET campaign_id=%s WHERE id=%s", (foreign["id"], identity)
            )
    response = owner.request("GET", "/models")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json()["global_shap"]["available"]
    version = response.json()["model_version"]
    for kind in ["model_card", "data_quality", "experiments"]:
        doc = owner.request("GET", "/models/" + version + "/documents/" + kind)
        assert doc.status_code == 200
        assert hashlib.sha256(doc.json()["content"].encode()).hexdigest() == doc.json()["sha256"]
    assert owner.request("GET", "/models/wrong/documents/model_card").status_code == 503
    assert owner.request("GET", "/models/" + version + "/documents/private").status_code == 404
    assert other.mutate("/auth/demo").status_code == 200
    other.bootstrap()
    assert other.request("GET", "/dashboard").json()["demo"]
    assert other.request("GET", "/models").status_code == 200
    assert other.request("GET", base + "/monitoring").status_code == 403
    assert command(other, base + "/reports", {}).status_code == 403


def test_empty_dashboard_filters_and_account_cascade(analytics_browser, auth_app):
    browser = analytics_browser
    empty = browser.request("GET", "/dashboard")
    assert empty.status_code == 200, empty.text
    assert empty.json()["rates"]["observed_conversion"] is None
    assert (
        browser.request("GET", "/dashboard?date_from=2030-02-01&date_to=2030-01-01").status_code
        == 422
    )
    assert browser.request("GET", "/dashboard?date_to=9999-12-31").status_code == 422
    row = active(browser, auth_app, count=2)
    assert (
        browser.request("GET", "/dashboard?date_from=2030-01-10&date_to=2030-01-10").json()[
            "campaigns"
        ]
        == 1
    )
    assert browser.request("GET", "/dashboard?date_from=2030-01-11").json()["campaigns"] == 0
    saved = command(browser, "/campaigns/" + row["id"] + "/reports", {})
    assert saved.status_code == 201
    assert (
        browser.mutate(
            "/account",
            {"password": "long private test password", "confirmation": "DELETE"},
            "DELETE",
        ).status_code
        == 204
    )
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM report_snapshots").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM monitoring_snapshots").fetchone()[0] == 0


def test_export_formula_safety_negative_numbers_and_page_boundaries():
    data = {
        "negative_money": "-2000",
        "unsafe": "=SUM(A1)",
        "text": "x" * 1000,
        "rows": list(range(180)),
    }
    output = as_csv(data)
    assert dict(list(csv.reader(io.StringIO(output)))[1:])["negative_money"] == "-2000"
    assert "'=SUM(A1)" in output
    pdf = as_pdf(data)
    assert len(re.findall(rb"/Type /Page ", pdf)) > 1
    reader = PdfReader(io.BytesIO(pdf), strict=True)
    assert len(reader.pages) > 1 and "rows[179] = 179" in reader.pages[-1].extract_text()
    assert len(entries(data)) == 183
