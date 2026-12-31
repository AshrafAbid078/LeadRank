from typing import Any
from uuid import UUID, uuid4

from psycopg import Connection


def record(connection: Connection[dict[str, Any]], action: str, actor: UUID | None = None) -> None:
    connection.execute(
        "INSERT INTO audit_logs(id,actor_id,action) VALUES (%s,%s,%s)",
        (uuid4(), actor, action),
    )
