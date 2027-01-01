from datetime import timedelta

import pytest
from conftest import Browser
from fastapi import HTTPException

from app.rate_limits import RateLimits


def test_csrf_origin_and_validation_do_not_expose_password(browser):
    data = {"email": "test@example.com", "password": "long synthetic password"}
    assert browser.request("POST", "/auth/signup", json=data).status_code == 403
    assert (
        browser.request(
            "POST",
            "/auth/signup",
            json=data,
            headers={"Origin": "https://other.example", "X-CSRF-Token": browser.csrf},
        ).status_code
        == 403
    )
    assert browser.mutate("/auth/signup", {**data, "owner_id": "attacker"}).status_code == 422
    invalid = browser.mutate("/auth/signup", {"email": "invalid", "password": "short-secret"})
    assert invalid.status_code == 422
    assert "short-secret" not in invalid.text
    oversized = browser.request(
        "POST",
        "/auth/signup",
        json={"email": "test@example.com", "password": "x" * 9000},
        headers={"Origin": "http://test", "X-CSRF-Token": browser.csrf},
    )
    assert oversized.status_code == 413
    assert oversized.json()["code"] == "request_too_large"
    assert oversized.json()["request_id"] == oversized.headers["x-request-id"]
    assert oversized.headers["cache-control"] == "no-store"


def test_rate_limit_recovers_and_throttles_signin(browser):
    for _ in range(10):
        assert (
            browser.mutate(
                "/auth/signin", {"email": "absent@example.com", "password": "wrong long password"}
            ).status_code
            == 401
        )
    response = browser.mutate(
        "/auth/signin", {"email": "absent@example.com", "password": "wrong long password"}
    )
    assert response.status_code == 429 and "retry-after" in response.headers
    clock = [0.0]
    limiter = RateLimits(clock=lambda: clock[0])
    limiter.check("one", 1)
    with pytest.raises(HTTPException) as error:
        limiter.check("one", 1)
    assert error.value.status_code == 429
    clock[0] = 61
    limiter.check("one", 1)


@pytest.mark.parametrize(
    ("path", "limit", "data"),
    [
        ("/auth/signup", 5, {"email": "absent@example.com", "password": "long test password"}),
        ("/auth/forgot", 5, {"email": "absent@example.com"}),
        ("/auth/reset", 5, {"token": "invalid-synthetic-token", "password": "long test password"}),
        ("/auth/demo", 10, None),
    ],
)
def test_each_authentication_limit(browser, path, limit, data):
    for _ in range(limit):
        browser.bootstrap()
        assert browser.mutate(path, data).status_code != 429
    browser.bootstrap()
    assert browser.mutate(path, data).status_code == 429


def test_delete_requires_fresh_password_and_exact_confirmation(browser):
    credentials = {"email": "owner@example.com", "password": "long private test password"}
    assert browser.mutate("/auth/signup", credentials).status_code == 201
    browser.bootstrap()
    assert (
        browser.mutate(
            "/account", {"password": credentials["password"], "confirmation": "delete"}, "DELETE"
        ).status_code
        == 422
    )
    for _ in range(5):
        assert (
            browser.mutate(
                "/account", {"password": "incorrect", "confirmation": "DELETE"}, "DELETE"
            ).status_code
            == 401
        )
    assert (
        browser.mutate(
            "/account", {"password": credentials["password"], "confirmation": "DELETE"}, "DELETE"
        ).status_code
        == 429
    )
    assert browser.request("GET", "/account").status_code == 200


def test_secure_cookie_and_absolute_expiry(auth_app):
    browser = Browser(auth_app[0])
    response = browser.bootstrap()
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert "no-store" in response.headers["cache-control"]
    # Bootstrap sessions expire after thirty minutes, regardless of idle refresh.
    auth_app[0].state.settings.cookie_secure = False
    browser = Browser(auth_app[0])
    browser.bootstrap()
    auth_app[2][0] += timedelta(minutes=31)
    assert browser.request("GET", "/account").status_code == 401


def test_session_bootstrap_has_a_rate_limit(browser):
    # The fixture has already made the first request in this sixty-second window.
    for _ in range(59):
        assert browser.request("GET", "/auth/session").status_code == 200
    assert browser.request("GET", "/auth/session").status_code == 429


def test_registered_session_limits_are_isolated_by_owner(browser, auth_app):
    from conftest import Browser

    assert (
        browser.mutate(
            "/auth/signup",
            {"email": "session-a@example.com", "password": "long synthetic password"},
        ).status_code
        == 201
    )
    for _ in range(120):
        assert browser.request("GET", "/auth/session").status_code == 200
    assert browser.request("GET", "/auth/session").status_code == 429
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signup",
            {"email": "session-b@example.com", "password": "long synthetic password"},
        ).status_code
        == 201
    )
    assert other.request("GET", "/auth/session").status_code == 200
