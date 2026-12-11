"""Unit tests for application settings and configuration validation."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Settings reads configuration values from environment variables.

    Covers: §13.4 Configuration.
    """
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db"
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db_test"
    )
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "45")
    monkeypatch.setenv("DB_POOL_SIZE", "15")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "25")

    settings = Settings(_env_file=None)

    assert settings.ENVIRONMENT == "test"
    assert settings.DATABASE_URL.endswith("/app_db")
    assert settings.TEST_DATABASE_URL.endswith("/app_db_test")
    assert settings.JWT_ALGORITHM == "HS256"
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 45
    assert settings.DB_POOL_SIZE == 15
    assert settings.DB_MAX_OVERFLOW == 25


def test_settings_load_from_dotenv_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Settings loads DATABASE_URL and TEST_DATABASE_URL from backend/.env.

    Covers: §13.4 Configuration, §19.3 Test infrastructure.
    """
    for var in ("ENVIRONMENT", "DATABASE_URL", "TEST_DATABASE_URL", "JWT_SECRET"):
        monkeypatch.delenv(var, raising=False)

    settings = Settings()

    assert settings.DATABASE_URL.startswith("postgresql+psycopg://")
    assert settings.TEST_DATABASE_URL.startswith("postgresql+psycopg://")
    assert settings.TEST_DATABASE_URL.endswith("_test")


@pytest.mark.parametrize("env_name", ["prod", "staging"])
def test_jwt_secret_required_outside_dev_and_test(
    monkeypatch: pytest.MonkeyPatch, env_name: str
) -> None:
    """Verify startup fails when JWT_SECRET is missing outside dev/test.

    Covers: TC-SEC-004, SEC-09, §13.4 Configuration.
    """
    monkeypatch.setenv("ENVIRONMENT", env_name)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db"
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db_test"
    )
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("short_secret", ["", "short", "a" * 31])
def test_jwt_secret_must_be_at_least_32_chars_in_prod(
    monkeypatch: pytest.MonkeyPatch, short_secret: str
) -> None:
    """Verify startup fails when JWT_SECRET is shorter than 32 characters in prod.

    Covers: TC-SEC-004, SEC-09, §13.4 Configuration.
    """
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db"
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db_test"
    )
    monkeypatch.setenv("JWT_SECRET", short_secret)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_jwt_secret_valid_in_prod(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify a 32+ character JWT_SECRET is accepted in prod.

    Covers: TC-SEC-004, SEC-09, §13.4 Configuration.
    """
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db"
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/app_db_test"
    )
    monkeypatch.setenv("JWT_SECRET", "s" * 32)

    settings = Settings(_env_file=None)

    assert len(settings.JWT_SECRET) >= 32
