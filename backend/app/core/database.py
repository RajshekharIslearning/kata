"""SQLAlchemy engine, declarative base, and test-database guard."""

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base with deterministic constraint naming conventions."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def validate_test_database_url(url: str) -> str:
    """Refuse to run tests unless the target database name ends with '_test'."""
    parsed = make_url(url)
    if not parsed.database or not parsed.database.endswith("_test"):
        raise ValueError(
            "Refusing to run tests: database name must end with '_test'."
        )
    return url


def create_db_engine(url: str) -> Engine:
    """Create a synchronous SQLAlchemy engine for the given database URL."""
    return create_engine(url, pool_pre_ping=True)
