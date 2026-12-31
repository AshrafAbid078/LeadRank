import csv
import io
from uuid import uuid4

SETTINGS = dict(
    name="Synthetic campaign",
    budget_minor=10000,
    cost_per_call_minor=2000,
    daily_capacity=3,
    start_date="2030-01-01",
    duration_days=7,
    value_per_subscription_minor=5000,
)


def command(browser, path, data=None, *, revision=None, method="POST", key=None):
    headers = {
        "Origin": "http://test",
        "X-CSRF-Token": browser.csrf,
        "Idempotency-Key": key or str(uuid4()),
    }
    if revision is not None:
        headers["If-Match"] = str(revision)
    return browser.request(method, path, json=data, headers=headers)


def create(browser, **changes):
    response = command(browser, "/campaigns", {**SETTINGS, **changes})
    assert response.status_code == 201, response.text
    return response.json()


def csv_bytes(browser, changes=None):
    source = browser.request("GET", "/samples/leads.csv")
    assert source.status_code == 200
    reader = csv.DictReader(io.StringIO(source.text))
    rows = list(reader)
    if changes:
        rows = changes(rows)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]) if rows else reader.fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode()


def upload(browser, campaign, payload=None):
    response = browser.request(
        "POST",
        "/campaigns/" + campaign["id"] + "/imports",
        files={
            "file": (
                "never-persist-this.csv",
                payload if payload is not None else csv_bytes(browser),
                "text/csv",
            )
        },
        headers={
            "Origin": "http://test",
            "X-CSRF-Token": browser.csrf,
            "If-Match": str(campaign["revision"]),
        },
    )
    return response


def validated(browser, campaign=None, payload=None):
    campaign = campaign or create(browser)
    response = upload(browser, campaign, payload)
    assert response.status_code == 200, response.text
    previewed = response.json()
    preview = previewed["import_preview"]
    response = command(
        browser,
        "/campaigns/" + campaign["id"] + "/imports/" + preview["id"] + "/accept",
        {"counts": preview["counts"]},
        revision=previewed["revision"],
    )
    assert response.status_code == 200, response.text
    return response.json()
