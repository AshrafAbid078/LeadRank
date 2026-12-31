from collections.abc import Awaitable, Callable, Mapping
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import Error as DatabaseError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from app.api.auth import router as auth_router
from app.api.campaigns import router as campaigns_router
from app.api.dependencies import utc_now
from app.api.health import router as health_router
from app.config import Settings
from app.rate_limits import RateLimits
from app.services.email import send_reset
from app.services.model_runtime import load_runtime


def failure(
    request: Request,
    status: int,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    codes = {
        400: "invalid_request",
        401: "authentication_required",
        403: "permission_denied",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict",
        410: "preview_expired",
        413: "request_too_large",
        415: "unsupported_media_type",
        422: "validation_failed",
        429: "rate_limited",
        503: "service_unavailable",
    }
    return JSONResponse(
        {
            "code": codes.get(status, "request_failed"),
            "detail": message,
            "request_id": request.state.request_id,
        },
        status_code=status,
        headers={
            **(headers or {}),
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Request-ID": request.state.request_id,
        },
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    api = FastAPI(title="LeadRank API", version="0.1.0")
    api.state.settings = settings if settings is not None else Settings()
    origin = api.state.settings.app_origin
    if api.state.settings.cookie_secure is False and origin not in {
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://127.0.0.1:3100",
    }:
        raise ValueError("Insecure cookies are allowed only for local development.")
    api.state.clock = utc_now
    api.state.rate_limits = RateLimits()
    api.state.deliver_reset = send_reset
    directory = api.state.settings.model_directory
    api.state.model = load_runtime(directory) if directory is not None else None
    api.include_router(health_router, prefix="/api/v1")
    api.include_router(auth_router, prefix="/api/v1")
    api.include_router(campaigns_router, prefix="/api/v1")

    @api.middleware("http")
    async def private_responses(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request.state.request_id = uuid4().hex
        private = request.url.path.startswith(
            ("/api/v1/auth", "/api/v1/account", "/api/v1/campaigns")
        )
        multipart = (
            request.headers.get("content-type", "").lower().startswith("multipart/form-data")
        )
        upload_route = (
            request.method == "POST"
            and request.url.path.startswith("/api/v1/campaigns/")
            and request.url.path.endswith("/imports")
            and len(request.url.path.split("/")) == 6
        )
        if (
            private
            and not (multipart and upload_route)
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
        ):
            try:
                if int(request.headers.get("content-length", "0")) > 8192:
                    return failure(request, 413, "Request is too large.")
            except ValueError:
                return failure(request, 400, "Invalid request size.")
            count = 0
            chunks = []
            async for chunk in request.stream():
                count += len(chunk)
                if count > 8192:
                    return failure(request, 413, "Request is too large.")
                chunks.append(chunk)
            # Cache only the already bounded authentication body for the route parser.
            request._body = b"".join(chunks)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        if private:
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @api.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
        return failure(request, 422, "Check the submitted fields and required headers.")

    @api.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
        return failure(request, error.status_code, str(error.detail), error.headers)

    @api.exception_handler(DatabaseError)
    async def database_unavailable(request: Request, error: DatabaseError) -> JSONResponse:
        return failure(request, 503, "Service temporarily unavailable.")

    return api


app = create_app()
