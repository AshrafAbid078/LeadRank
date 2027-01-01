from typing import Any
from uuid import UUID, uuid4

from psycopg import Connection

from app.context import clock, request_id


def record(connection: Connection[dict[str, Any]], action: str, actor: UUID | None = None) -> None:
    connection.execute(
        "INSERT INTO audit_logs(id,actor_id,action,request_id,created_at) VALUES (%s,%s,%s,%s,%s)",
        (uuid4(), actor, action, request_id.get(), clock.get()()),
    )
