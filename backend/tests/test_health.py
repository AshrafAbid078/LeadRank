import asyncio

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from psycopg import OperationalError
from pydantic import SecretStr

from app.config import Settings
from app.db import session
from app.main import create_app


def get(api: FastAPI, route: str) -> Response:
    async def fetch() -> Response:
        async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
            return await client.get(f"/api/v1/{route}")

    return asyncio.run(fetch())


def test_liveness_does_not_require_postgresql() -> None:
    api = create_app(Settings(_env_file=None, database_url=None))
    response = get(api, "health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"


def test_readiness_fails_without_database_configuration() -> None:
    api = create_app(Settings(_env_file=None, database_url=None))
    response = get(api, "ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}
    assert response.headers["cache-control"] == "no-store"


def test_readiness_does_not_expose_connection_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OperationalError("private host and credentials")

    monkeypatch.setattr(session, "connect", fail)
    settings = Settings(_env_file=None, database_url=SecretStr("postgresql://example/ignored"))
    response = get(create_app(settings), "ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}
