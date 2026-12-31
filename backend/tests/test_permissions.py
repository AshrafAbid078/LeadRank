from conftest import Browser
from fastapi import Depends
from psycopg import connect

from app.api.dependencies import registered


def test_two_users_only_read_their_account_and_demo_cannot_mutate(browser, auth_app):
    assert (
        browser.mutate(
            "/auth/signup", {"email": "a@example.com", "password": "long private password a"}
        ).status_code
        == 201
    )
    user_a = browser.request("GET", "/account").json()
    other = Browser(auth_app[0])
    other.bootstrap()
    assert (
        other.mutate(
            "/auth/signup", {"email": "b@example.com", "password": "long private password b"}
        ).status_code
        == 201
    )
    user_b = other.request("GET", "/account").json()
    assert user_a["id"] != user_b["id"]
    assert browser.request("GET", "/account?owner_id=" + user_b["id"]).json() == user_a
    other.bootstrap()
    assert other.mutate("/auth/demo").status_code == 200
    other.bootstrap()
    assert other.request("GET", "/account").status_code == 403
    assert (
        other.mutate(
            "/account", {"password": "long private password b", "confirmation": "DELETE"}, "DELETE"
        ).status_code
        == 403
    )
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 2


def test_future_private_routes_use_shared_registered_guard(browser, auth_app):
    @auth_app[0].get("/api/v1/test-private")
    def private(session=Depends(registered)):
        return {"owner": str(session["owner_id"])}

    assert browser.request("GET", "/test-private").status_code == 403
    browser.mutate("/auth/demo")
    assert browser.request("GET", "/test-private").status_code == 403
