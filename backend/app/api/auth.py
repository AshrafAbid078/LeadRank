from datetime import timedelta
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response

from app.api.dependencies import (
    check_origin,
    connection,
    csrf_session,
    current_session,
    now,
    registered,
)
from app.schemas.auth import Credentials, DeleteRequest, EmailRequest, ResetRequest
from app.security import COOKIE, csrf_token
from app.services import accounts
from app.services.audit import record

router = APIRouter(tags=["Accounts"])
ACKNOWLEDGEMENT = {"message": "If this email can receive a reset link, it will arrive shortly."}


def throttle(request: Request, operation: str, limit: int) -> None:
    address = request.client.host if request.client else "unknown"
    request.app.state.rate_limits.check(operation + ":" + address, limit)


@router.get("/auth/session")
def session_status(request: Request, response: Response) -> dict[str, Any]:
    throttle(request, "session", 60)
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Request origin is not allowed.")
    origin = request.headers.get("origin")
    if origin is not None:
        check_origin(request)
    settings = request.app.state.settings
    try:
        session = current_session(request)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        with connection(settings) as db:
            db.execute(
                """DELETE FROM sessions WHERE token_digest IN
                   (SELECT token_digest FROM sessions WHERE expires_at<=%s
                    ORDER BY expires_at LIMIT 500)""",
                (now(request),),
            )
            db.execute(
                """DELETE FROM reset_tokens WHERE digest IN
                   (SELECT digest FROM reset_tokens WHERE expires_at<=%s LIMIT 500)""",
                (now(request),),
            )
            db.execute(
                """DELETE FROM audit_logs WHERE id IN
                   (SELECT id FROM audit_logs WHERE created_at<%s ORDER BY created_at LIMIT 500)""",
                (now(request) - timedelta(days=180),),
            )
            return accounts.set_session(db, settings, response, now(request), "anonymous")
    return {
        "role": session["role"],
        "owner_id": str(session["owner_id"]) if session["owner_id"] else None,
        "expires_at": session["expires_at"].isoformat(),
        "csrf_token": csrf_token(request.cookies.get(COOKIE, "")),
    }


@router.post("/auth/signup", status_code=201)
def signup(
    data: Credentials,
    request: Request,
    response: Response,
    session: dict[str, Any] = Depends(csrf_session),
) -> dict[str, Any]:
    throttle(request, "signup", 5)
    return accounts.signup(request.app.state.settings, data, session, response, now(request))


@router.post("/auth/signin")
def signin(
    data: Credentials,
    request: Request,
    response: Response,
    session: dict[str, Any] = Depends(csrf_session),
) -> dict[str, Any]:
    throttle(request, "signin", 10)
    return accounts.signin(request.app.state.settings, data, session, response, now(request))


@router.post("/auth/demo")
def demo(
    request: Request,
    response: Response,
    session: dict[str, Any] = Depends(csrf_session),
) -> dict[str, Any]:
    throttle(request, "demo", 10)
    with connection(request.app.state.settings) as db:
        return accounts.set_session(
            db,
            request.app.state.settings,
            response,
            now(request),
            "demo",
            old_digest=session["token_digest"],
        )


@router.post("/auth/signout", status_code=204)
def signout(
    request: Request,
    response: Response,
    session: dict[str, Any] = Depends(csrf_session),
) -> None:
    with connection(request.app.state.settings) as db:
        db.execute("DELETE FROM sessions WHERE token_digest=%s", (session["token_digest"],))
        record(db, "signout", session["owner_id"])
    response.delete_cookie(
        COOKIE, secure=request.app.state.settings.cookie_secure, httponly=True, samesite="lax"
    )


@router.post("/auth/forgot", status_code=202)
def forgot(
    data: EmailRequest,
    request: Request,
    background: BackgroundTasks,
    session: dict[str, Any] = Depends(csrf_session),
) -> dict[str, str]:
    throttle(request, "forgot", 5)
    raw = accounts.issue_reset(request.app.state.settings, data.email, now(request))
    if raw:

        def deliver() -> None:
            try:
                request.app.state.deliver_reset(request.app.state.settings, data.email, raw)
            except (httpx.HTTPError, OSError):
                pass

        background.add_task(deliver)
    return ACKNOWLEDGEMENT


@router.post("/auth/reset", status_code=204)
def reset(
    data: ResetRequest,
    request: Request,
    response: Response,
    session: dict[str, Any] = Depends(csrf_session),
) -> None:
    throttle(request, "reset", 5)
    accounts.reset_password(request.app.state.settings, data, now(request))
    response.delete_cookie(
        COOKIE, secure=request.app.state.settings.cookie_secure, httponly=True, samesite="lax"
    )


@router.get("/account")
def account(request: Request, session: dict[str, Any] = Depends(registered)) -> dict[str, Any]:
    with connection(request.app.state.settings) as db:
        user = db.execute(
            "SELECT id,email,created_at FROM users WHERE id=%s", (session["owner_id"],)
        ).fetchone()
    if not user:
        raise HTTPException(401, "Sign in again.")
    return user


@router.delete("/account", status_code=204)
def delete_account(
    data: DeleteRequest,
    request: Request,
    response: Response,
    session: dict[str, Any] = Depends(csrf_session),
) -> None:
    if session["role"] != "registered":
        raise HTTPException(403, "Sign in with a registered account.")
    throttle(request, "delete", 5)
    accounts.delete_account(request.app.state.settings, session["owner_id"], data.password)
    response.delete_cookie(
        COOKIE, secure=request.app.state.settings.cookie_secure, httponly=True, samesite="lax"
    )
