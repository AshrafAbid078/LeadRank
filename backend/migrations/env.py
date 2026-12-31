from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.config import Settings

url = context.config.attributes.get("database_url")
if not url:
    configured = Settings().database_url
    if configured is None:
        raise ValueError("DATABASE_URL is required.")
    url = configured.get_secret_value()
url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url, poolclass=NullPool)
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
