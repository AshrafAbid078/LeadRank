from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, Response
from psycopg import Connection
from psycopg.errors import UniqueViolation

from app.api.dependencies import connection
from app.config import Settings
from app.schemas.auth import Credentials, ResetRequest
from app.security import (
    COOKIE,
    DUMMY_HASH,
    csrf_token,
    digest,
    hash_password,
    token,
    verify_password,
)
from app.services.audit import record


def set_session(
    db: Connection[dict[str, Any]],
    settings: Settings,
    response: Response,
    timestamp: datetime,
    role: str,
    owner_id: UUID | None = None,
    old_digest: str | None = None,
) -> dict[str, Any]:
    if old_digest:
        db.execute("DELETE FROM sessions WHERE token_digest=%s", (old_digest,))
    raw = token()
    hours = settings.session_hours if role == "registered" else 0.5
    expires = timestamp + timedelta(hours=hours)
    db.execute(
        """INSERT INTO sessions(token_digest,owner_id,role,created_at,expires_at,last_seen_at)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (digest(raw), owner_id, role, timestamp, expires, timestamp),
    )
    response.set_cookie(
        COOKIE,
        raw,
        max_age=int(hours * 3600),
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {
        "role": role,
        "owner_id": str(owner_id) if owner_id else None,
        "expires_at": expires.isoformat(),
        "csrf_token": csrf_token(raw),
    }


def signup(
    settings: Settings,
    data: Credentials,
    session: dict[str, Any],
    response: Response,
    timestamp: datetime,
) -> dict[str, Any]:
    encoded = hash_password(data.password)
    owner = uuid4()
    try:
        with connection(settings) as db:
            db.execute(
                "INSERT INTO users(id,email,password_hash) VALUES (%s,%s,%s)",
                (owner, data.email, encoded),
            )
            result = set_session(
                db, settings, response, timestamp, "registered", owner, session["token_digest"]
            )
            record(db, "signup", owner)
    except UniqueViolation as exc:
        raise HTTPException(409, "An account with that email already exists.") from exc
    return result


def signin(
    settings: Settings,
    data: Credentials,
    session: dict[str, Any],
    response: Response,
    timestamp: datetime,
) -> dict[str, Any]:
    with connection(settings) as db:
        user = db.execute(
            "SELECT id,password_hash FROM users WHERE email=%s", (data.email,)
        ).fetchone()
    valid = verify_password(user["password_hash"] if user else DUMMY_HASH, data.password)
    if not user or not valid:
        raise HTTPException(401, "Email or password is incorrect.")
    with connection(settings) as db:
        current = db.execute(
            "SELECT password_hash FROM users WHERE id=%s FOR UPDATE", (user["id"],)
        ).fetchone()
        if not current or current["password_hash"] != user["password_hash"]:
            raise HTTPException(401, "Email or password is incorrect.")
        result = set_session(
            db, settings, response, timestamp, "registered", user["id"], session["token_digest"]
        )
        record(db, "signin", user["id"])
        return result


def issue_reset(settings: Settings, email: str, timestamp: datetime) -> str | None:
    raw = token()
    with connection(settings) as db:
        user = db.execute("SELECT id FROM users WHERE email=%s FOR UPDATE", (email,)).fetchone()
        if not user:
            return None
        db.execute("DELETE FROM reset_tokens WHERE owner_id=%s", (user["id"],))
        db.execute(
            "INSERT INTO reset_tokens(digest,owner_id,expires_at) VALUES (%s,%s,%s)",
            (digest(raw), user["id"], timestamp + timedelta(minutes=20)),
        )
        record(db, "reset_requested", user["id"])
    return raw


def reset_password(settings: Settings, data: ResetRequest, timestamp: datetime) -> None:
    encoded = hash_password(data.password)
    with connection(settings) as db:
        found = db.execute(
            "SELECT owner_id FROM reset_tokens WHERE digest=%s", (digest(data.token),)
        ).fetchone()
        if not found:
            raise HTTPException(400, "Reset link is invalid or expired.")
        owner = found["owner_id"]
        db.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (owner,))
        used = db.execute(
            """UPDATE reset_tokens SET consumed_at=%s WHERE digest=%s AND consumed_at IS NULL
               AND expires_at>%s RETURNING owner_id""",
            (timestamp, digest(data.token), timestamp),
        ).fetchone()
        if not used:
            raise HTTPException(400, "Reset link is invalid or expired.")
        db.execute("UPDATE users SET password_hash=%s WHERE id=%s", (encoded, owner))
        db.execute("DELETE FROM sessions WHERE owner_id=%s", (owner,))
        db.execute(
            "DELETE FROM reset_tokens WHERE owner_id=%s AND digest<>%s", (owner, digest(data.token))
        )
        record(db, "password_reset", owner)


def delete_account(settings: Settings, owner: UUID, password: str) -> None:
    with connection(settings) as db:
        user = db.execute(
            "SELECT password_hash FROM users WHERE id=%s FOR UPDATE", (owner,)
        ).fetchone()
        if not user or not verify_password(user["password_hash"], password):
            raise HTTPException(401, "Password is incorrect.")
        # Remove identifying audit references while retaining the minimal deletion event.
        db.execute("UPDATE audit_logs SET actor_id=NULL,object_id=NULL WHERE actor_id=%s", (owner,))
        record(db, "account_deleted")
        db.execute("DELETE FROM users WHERE id=%s", (owner,))
