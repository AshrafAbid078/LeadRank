from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

from conftest import Browser
from psycopg import connect

PASSWORD = "correct horse battery staple"
DATA = {"email": "owner@example.com", "password": PASSWORD}


def test_signup_signin_logout_and_private_account(browser, auth_app):
    original = browser.cookies.get("leadrank_session")
    response = browser.mutate("/auth/signup", DATA)
    assert response.status_code == 201
    assert browser.cookies.get("leadrank_session") != original
    assert response.json()["role"] == "registered"
    assert browser.request("GET", "/account").json()["email"] == DATA["email"]
    with connect(auth_app[1]) as db:
        stored = db.execute("SELECT password_hash FROM users").fetchone()[0]
        assert stored.startswith("$argon2id$")
        assert PASSWORD not in stored
    browser.bootstrap()
    assert browser.mutate("/auth/signout").status_code == 204
    assert browser.request("GET", "/account").status_code == 401
    browser.bootstrap()
    assert (
        browser.mutate("/auth/signin", {**DATA, "password": "a wrong password"}).status_code == 401
    )
    assert browser.mutate("/auth/signin", DATA).status_code == 200


def test_absolute_session_expiry_after_recent_activity(browser, auth_app):
    assert browser.mutate("/auth/signup", DATA).status_code == 201
    with connect(auth_app[1]) as db:
        db.execute(
            "UPDATE sessions SET last_seen_at=%s",
            (auth_app[2][0] + timedelta(hours=7, minutes=59),),
        )
    auth_app[2][0] += timedelta(hours=8, seconds=1)
    assert browser.request("GET", "/account").status_code == 401


def test_neutral_forgot_and_single_use_reset_revokes_all_sessions(browser, auth_app):
    assert browser.mutate("/auth/signup", DATA).status_code == 201
    browser.bootstrap()
    second = Browser(auth_app[0])
    second.bootstrap()
    assert second.mutate("/auth/signin", DATA).status_code == 200
    new = browser.mutate("/auth/forgot", {"email": DATA["email"]})
    absent = browser.mutate("/auth/forgot", {"email": "absent@example.com"})
    assert new.status_code == absent.status_code == 202 and new.json() == absent.json()
    recipient, reset_token = auth_app[3][-1]
    assert recipient == DATA["email"]
    assert reset_token not in str(new.json())
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT digest FROM reset_tokens").fetchone()[0] != reset_token
    third = Browser(auth_app[0])
    third.bootstrap()
    fourth = Browser(auth_app[0])
    fourth.bootstrap()
    data = {"token": reset_token, "password": "new correct horse battery"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(
            pool.map(lambda client: client.mutate("/auth/reset", data).status_code, [third, fourth])
        )
    assert sorted(replies) == [204, 400]
    assert browser.request("GET", "/account").status_code == 401
    assert second.request("GET", "/account").status_code == 401
    third.bootstrap()
    assert third.mutate("/auth/signin", {**DATA, "password": data["password"]}).status_code == 200


def test_expiry_and_deleted_account(browser, auth_app):
    browser.mutate("/auth/signup", DATA)
    browser.bootstrap()
    browser.mutate("/auth/forgot", {"email": DATA["email"]})
    reset_token = auth_app[3][-1][1]
    auth_app[2][0] += timedelta(minutes=21)
    public = Browser(auth_app[0])
    public.bootstrap()
    assert (
        public.mutate("/auth/reset", {"token": reset_token, "password": PASSWORD}).status_code
        == 400
    )
    auth_app[2][0] += timedelta(minutes=31)
    assert browser.request("GET", "/account").status_code == 401
    public.bootstrap()
    assert public.mutate("/auth/signin", DATA).status_code == 200
    public.bootstrap()
    assert (
        public.mutate(
            "/account", {"password": PASSWORD, "confirmation": "DELETE"}, method="DELETE"
        ).status_code
        == 204
    )
    assert public.request("GET", "/account").status_code == 401
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 0
        assert (
            db.execute("SELECT count(*) FROM sessions WHERE owner_id IS NOT NULL").fetchone()[0]
            == 0
        )
        assert (
            db.execute("SELECT count(*) FROM audit_logs WHERE actor_id IS NOT NULL").fetchone()[0]
            == 0
        )
        assert db.execute("SELECT count(*) FROM reset_tokens").fetchone()[0] == 0


def test_replaced_reset_and_unavailable_delivery(browser, auth_app):
    assert browser.mutate("/auth/signup", DATA).status_code == 201
    browser.bootstrap()
    browser.mutate("/auth/forgot", {"email": DATA["email"]})
    first = auth_app[3][-1][1]
    browser.mutate("/auth/forgot", {"email": DATA["email"]})
    assert auth_app[3][-1][1] != first
    assert browser.mutate("/auth/reset", {"token": first, "password": PASSWORD}).status_code == 400

    def unavailable(*args):
        raise OSError("Synthetic mail outage")

    auth_app[0].state.deliver_reset = unavailable
    known = browser.mutate("/auth/forgot", {"email": DATA["email"]})
    absent = browser.mutate("/auth/forgot", {"email": "absent@example.com"})
    assert known.status_code == absent.status_code == 202
    assert known.json() == absent.json()


def test_audit_cleanup_is_bounded_and_keeps_recent_events(browser, auth_app):
    cutoff = auth_app[2][0] - timedelta(days=180)
    with connect(auth_app[1]) as db:
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO audit_logs(id,action,created_at) VALUES (%s,'synthetic',%s)",
                [(uuid4(), cutoff - timedelta(seconds=1)) for _ in range(501)]
                + [(uuid4(), cutoff)],
            )
    browser.cookies.clear()
    browser.bootstrap()
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM audit_logs").fetchone()[0] == 2
    browser.cookies.clear()
    browser.bootstrap()
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT count(*) FROM audit_logs").fetchone()[0] == 1
        assert db.execute("SELECT created_at FROM audit_logs").fetchone()[0] == cutoff
