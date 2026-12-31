from pathlib import Path

from alembic import command
from alembic.config import Config
from psycopg import connect


def test_identity_schema_round_trip(auth_app):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = auth_app[1]
    command.downgrade(config, "base")
    with connect(auth_app[1]) as db:
        assert db.execute("SELECT to_regclass('users')").fetchone()[0] is None
    command.upgrade(config, "head")
    with connect(auth_app[1]) as db:
        assert (
            db.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "0002_campaigns"
        )
        assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
