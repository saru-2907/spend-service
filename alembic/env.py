from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# ── Reuse the app's own settings (already loads .env via pydantic-settings) ──
from app.config import settings
from app.models.base import Base
from app.models import *  # noqa: F401,F403 — registers all models onto Base.metadata

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Point Alembic at your metadata ──
target_metadata = Base.metadata

# ── Build a sync-compatible DB URL for Alembic ──
# Your app uses asyncpg for FastAPI's async engine, but Alembic's default
# runner is synchronous. Reuse the same DATABASE_URL, strip any Prisma
# ?schema= param (same as database.py does), and force the psycopg2 dialect.
db_url = settings.DATABASE_URL
if "?schema=" in db_url:
    db_url = db_url.split("?schema=")[0]
if db_url.startswith("postgresql+asyncpg://"):
    db_url = db_url.replace("postgresql+asyncpg://", "postgresql://", 1)
# plain "postgresql://" also works fine as-is with psycopg2 installed

config.set_main_option("sqlalchemy.url", db_url)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()