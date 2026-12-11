"""Alembic migration lifecycle, schema-drift, and empty-seed tests."""

from alembic import command
from sqlalchemy import inspect, text

from app.core.database import create_db_engine
from tests.conftest import build_alembic_config


def test_alembic_upgrade_head_creates_all_tables(test_database_url: str) -> None:
    """Verify alembic upgrade head creates users, events, and bookings tables.

    Covers: TC-DB-008, SRS §15, NFR-REPRO-01.
    """
    cfg = build_alembic_config(test_database_url)
    command.upgrade(cfg, "head")

    engine = create_db_engine(test_database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {"users", "events", "bookings"}.issubset(tables)
    finally:
        engine.dispose()


def test_alembic_downgrade_base_and_upgrade_head(test_database_url: str) -> None:
    """Verify migrations cleanly downgrade to base and re-upgrade to head.

    Covers: TC-DB-008, SRS §15, §22.3.
    """
    cfg = build_alembic_config(test_database_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    engine = create_db_engine(test_database_url)
    try:
        tables_after_down = set(inspect(engine).get_table_names())
        assert not ({"users", "events", "bookings"} & tables_after_down)

        command.upgrade(cfg, "head")
        tables_after_up = set(inspect(engine).get_table_names())
        assert {"users", "events", "bookings"}.issubset(tables_after_up)
    finally:
        engine.dispose()


def test_alembic_check_detects_no_schema_drift(test_database_url: str) -> None:
    """Verify alembic check reports no model/schema drift against head.

    Covers: TC-DB-008, SRS §15, §22.3.
    """
    cfg = build_alembic_config(test_database_url)
    command.upgrade(cfg, "head")
    command.check(cfg)


def test_migrations_do_not_seed_users_or_admins(test_database_url: str) -> None:
    """Verify migrations never seed user or admin accounts.

    Covers: TC-ADMIN-007, FR-ADMIN-003, SRS §15.4.
    """
    cfg = build_alembic_config(test_database_url)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    engine = create_db_engine(test_database_url)
    try:
        with engine.connect() as conn:
            user_count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar_one()
        assert user_count == 0
    finally:
        engine.dispose()
