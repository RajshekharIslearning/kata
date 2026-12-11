"""Shared pytest fixtures for real PostgreSQL database and migration tests."""

from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.database import create_db_engine, validate_test_database_url

BACKEND_DIR = Path(__file__).resolve().parents[1]


def build_alembic_config(test_database_url: str) -> Config:
    """Create an Alembic Config pointing strictly to the validated test database."""
    validated_url = validate_test_database_url(test_database_url)
    ini_path = BACKEND_DIR / "alembic.ini"
    if not ini_path.exists():
        raise FileNotFoundError(f"Missing Alembic config: {ini_path}")
    cfg = Config(str(ini_path))
    # Escape '%' for ConfigParser BasicInterpolation (e.g. URL-encoded passwords).
    cfg.set_main_option("sqlalchemy.url", validated_url.replace("%", "%%"))
    return cfg


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """Load and validate TEST_DATABASE_URL (must end with '_test')."""
    settings = Settings()
    return validate_test_database_url(settings.TEST_DATABASE_URL)


@pytest.fixture(scope="session")
def db_engine(test_database_url: str) -> Generator[Engine, None, None]:
    """Run Alembic migrations to head on the test database and yield an Engine."""
    cfg = build_alembic_config(test_database_url)
    command.upgrade(cfg, "head")
    engine = create_db_engine(test_database_url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    """Yield a clean SQLAlchemy Session after truncating all tables."""
    with db_engine.begin() as conn:
        conn.execute(
            text("TRUNCATE TABLE bookings, events, users RESTART IDENTITY CASCADE")
        )
    session_factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
