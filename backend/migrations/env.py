"""Alembic migration environment configured from application settings."""

from logging.config import fileConfig
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import create_engine, pool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.bookings.models import Booking  # noqa: E402, F401
from app.core.config import Settings  # noqa: E402
from app.core.database import Base, validate_test_database_url  # noqa: E402
from app.events.models import Event  # noqa: E402, F401
from app.users.models import User  # noqa: E402, F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _resolve_database_url() -> str:
    """Resolve target DB URL from override or Settings, enforcing _test guard."""
    settings = Settings()
    override_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    if override_url:
        if settings.ENVIRONMENT == "test" or override_url == settings.TEST_DATABASE_URL:
            return validate_test_database_url(override_url)
        return override_url
    if settings.ENVIRONMENT == "test":
        return validate_test_database_url(settings.TEST_DATABASE_URL)
    return settings.DATABASE_URL


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = _resolve_database_url()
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
    url = _resolve_database_url()
    connectable = create_engine(url, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
