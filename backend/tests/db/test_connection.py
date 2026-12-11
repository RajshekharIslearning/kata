"""Database connection and test-database guard tests."""

import pytest
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import Base, create_db_engine, validate_test_database_url


@pytest.mark.parametrize(
    "bad_url",
    [
        "postgresql+psycopg://user:pass@localhost:5432/event_booking",
        "postgresql+psycopg://user:pass@localhost:5432/prod",
        "postgresql+psycopg://user:pass@localhost:5432/tickets_dev",
        "sqlite:///:memory:",
    ],
)
def test_guard_rejects_non_test_database_url(bad_url: str) -> None:
    """Verify tests refuse to run if the database name does not end in '_test'.

    Covers: DEC-006, §13.4 Configuration, §19.3 Test infrastructure.
    """
    with pytest.raises(ValueError, match="_test"):
        validate_test_database_url(bad_url)


def test_guard_accepts_test_database_url() -> None:
    """Verify a PostgreSQL URL whose database name ends in '_test' is accepted.

    Covers: DEC-006, §19.3 Test infrastructure.
    """
    url = "postgresql+psycopg://user:pass@localhost:5432/event_booking_test"
    assert validate_test_database_url(url) == url


def test_metadata_uses_naming_convention() -> None:
    """Verify SQLAlchemy MetaData defines deterministic constraint naming keys.

    Covers: §15 Database Design intro.
    """
    expected_keys = {"pk", "fk", "uq", "ck", "ix"}
    assert expected_keys.issubset(Base.metadata.naming_convention.keys())


def test_select_1_on_test_database() -> None:
    """Verify real PostgreSQL connectivity on TEST_DATABASE_URL via SELECT 1.

    Covers: DEC-002, DEC-006, §19.3 Test infrastructure, NFR-OBS-02.
    """
    settings = Settings()
    test_url = validate_test_database_url(settings.TEST_DATABASE_URL)
    engine = create_db_engine(test_url)
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.scalar_one() == 1
    finally:
        engine.dispose()
