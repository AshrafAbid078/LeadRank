import asyncio
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from psycopg import connect, sql
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app


class Browser:
    def __init__(self, app):
        self.app = app
        self.cookies = httpx.Cookies()
        self.csrf = ""

    def request(self, method, path, *, json=None, headers=None, files=None, content=None):
        async def send():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://test",
                cookies=self.cookies,
            ) as client:
                response = await client.request(
                    method,
                    "/api/v1" + path,
                    json=json,
                    headers=headers,
                    files=files,
                    content=content,
                )
                self.cookies = client.cookies
                return response

        return asyncio.run(send())

    def bootstrap(self):
        response = self.request("GET", "/auth/session")
        assert response.status_code == 200
        self.csrf = response.json()["csrf_token"]
        return response

    def mutate(self, path, data=None, method="POST"):
        return self.request(
            method, path, json=data, headers={"Origin": "http://test", "X-CSRF-Token": self.csrf}
        )


@pytest.fixture
def auth_app(tmp_path):
    settings = Settings()
    if settings.database_url is None:
        pytest.skip("PostgreSQL is required for auth integration tests.")
    url = settings.database_url.get_secret_value()
    namespace = "test_" + uuid4().hex
    try:
        with connect(url) as db:
            db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(namespace)))
    except Exception as exc:
        pytest.fail("Test PostgreSQL is unavailable: " + type(exc).__name__)
    parsed = urlsplit(url)
    query = dict(parse_qsl(parsed.query))
    query["options"] = "-csearch_path=" + namespace + " -cTimeZone=UTC"
    isolated = urlunsplit(parsed._replace(query=urlencode(query, quote_via=quote)))
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = isolated
    try:
        command.upgrade(config, "head")
        app = create_app(
            Settings(
                _env_file=None,
                database_url=SecretStr(isolated),
                app_origin="http://test",
                cookie_secure=True,
                reset_delivery="disabled",
            )
        )
        clock = [datetime.now(UTC)]
        app.state.clock = lambda: clock[0]
        mail = []
        app.state.deliver_reset = lambda settings, recipient, token: mail.append((recipient, token))
        yield app, isolated, clock, mail
    finally:
        with connect(url) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace)))


@pytest.fixture
def browser(auth_app):
    result = Browser(auth_app[0])
    # Secure cookies require an HTTPS base URL in the real browser. HTTPX receives
    # an explicit localhost-only cookie jar in these API tests instead.
    auth_app[0].state.settings.cookie_secure = False
    result.bootstrap()
    return result


@pytest.fixture
def campaign_browser(browser, auth_app, tmp_path):
    from scripts.synthetic_model import make_model

    from app.services.model_runtime import load_runtime

    make_model(tmp_path / "model")
    auth_app[0].state.model = load_runtime(tmp_path / "model")
    assert (
        browser.mutate(
            "/auth/signup",
            {"email": "campaign-owner@example.com", "password": "long private test password"},
        ).status_code
        == 201
    )
    browser.bootstrap()
    return browser
