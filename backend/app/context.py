"""Per-request clock and correlation ID, propagated into API worker threads."""

from collections.abc import Callable
from contextvars import ContextVar
from datetime import UTC, datetime

clock: ContextVar[Callable[[], datetime]] = ContextVar(
    "leadrank_clock", default=lambda: datetime.now(UTC)
)
request_id: ContextVar[str | None] = ContextVar("leadrank_request_id", default=None)
