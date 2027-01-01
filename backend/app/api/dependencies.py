import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Depends, HTTPException, Request
from psycopg import Connection, connect
from psycopg.rows import dict_row

from app.config import Settings
from app.security import COOKIE, csrf_token, digest


class SessionExpired(HTTPException):
    application_code = "session_expired"

    def __init__(self) -> None:
        super().__init__(401, "Sign in again.")


@contextmanager
def connection(settings: Settings) -> Iterator[Connection[dict[str, Any]]]:
    if settings.database_url is None:
        raise HTTPException(503, "Database unavailable.")
    with connect(
        settings.database_url.get_secret_value(), connect_timeout=3, row_factory=dict_row
    ) as db:
        yield db


def now(request: Request) -> datetime:
    return request.app.state.clock()


def current_session(request: Request) -> dict[str, Any]:
    raw = request.cookies.get(COOKIE, "")
    if len(raw) > 128:
        raise SessionExpired()
    settings = request.app.state.settings
    timestamp = now(request)
    with connection(settings) as db:
        session = db.execute(
            """UPDATE sessions SET last_seen_at=%s
               WHERE token_digest=%s AND expires_at>%s AND last_seen_at>%s
               RETURNING token_digest,owner_id,role,expires_at""",
            (
                timestamp,
                digest(raw),
                timestamp,
                timestamp - timedelta(minutes=settings.session_idle_minutes),
            ),
        ).fetchone()
    if not session:
        raise SessionExpired()
    from app.services.retention import maintain

    maintain(settings, timestamp)
    return session


def check_origin(request: Request) -> None:
    expected = request.app.state.settings.app_origin.rstrip("/")
    allowed = {expected}
    if not request.app.state.settings.cookie_secure:
        allowed.add(expected.replace("127.0.0.1", "localhost"))
        allowed.add(expected.replace("localhost", "127.0.0.1"))
    if (
        request.headers.get("origin") not in allowed
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        raise HTTPException(403, "Request origin is not allowed.")


def csrf_session(
    request: Request, session: dict[str, Any] = Depends(current_session)
) -> dict[str, Any]:
    check_origin(request)
    supplied = request.headers.get("x-csrf-token", "")
    expected = csrf_token(request.cookies.get(COOKIE, ""))
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(403, "Refresh the page and try again.")
    return session


def registered(session: dict[str, Any] = Depends(current_session)) -> dict[str, Any]:
    if session["role"] != "registered":
        raise HTTPException(403, "Sign in with a registered account.")
    return session


def utc_now() -> datetime:
    return datetime.now(UTC)
