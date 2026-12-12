"""SQLAlchemy engine, declarative base, session dependency, and test guard."""

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings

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


@lru_cache
def _get_sessionmaker() -> sessionmaker[Session]:
    """Lazily initialize the application sessionmaker from Settings."""
    settings = Settings()
    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
    )
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    """Yield a request-scoped SQLAlchemy session, rolling back on error."""
    session = _get_sessionmaker()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
