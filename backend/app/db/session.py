from psycopg import Error, connect

from app.config import Settings


def database_is_ready(settings: Settings) -> bool:
    if settings.database_url is None:
        return False
    database_url = settings.database_url.get_secret_value().strip()
    if not database_url:
        return False

    try:
        with connect(database_url, connect_timeout=3) as connection:
            connection.execute("SET LOCAL statement_timeout = '2s'")
            return connection.execute("SELECT 1").fetchone() == (1,)
    except Error:
        return False
