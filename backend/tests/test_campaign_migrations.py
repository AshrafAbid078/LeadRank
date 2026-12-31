from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from psycopg import connect


def test_upgrade_preserves_p5_accounts_and_application_rollback(auth_app):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    command.downgrade(config, "0001_identity")
    owner = uuid4()
    with connect(auth_app[1]) as db:
        db.execute(
            "INSERT INTO users(id,email,password_hash) VALUES (%s,%s,%s)",
            (owner, "migration-fixture@example.com", "synthetic-test-hash"),
        )
    command.upgrade(config, "head")
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT id FROM users WHERE id=%s", (owner,)).fetchone()[0] == owner
        assert db.execute("SELECT count(*) FROM campaigns").fetchone()[0] == 0
    command.downgrade(config, "0001_identity")
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT id FROM users WHERE id=%s", (owner,)).fetchone()[0] == owner
        assert db.execute("SELECT to_regclass('campaigns')").fetchone()[0] is None
    command.upgrade(config, "head")
