"""Operational health-check endpoint verifying PostgreSQL connectivity."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.errors import ServiceUnavailable

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check(session: Session = Depends(get_session)) -> dict[str, str]:
    """Return 200 when PostgreSQL responds to SELECT 1, or 503 otherwise."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise ServiceUnavailable() from exc
    return {"status": "ok"}
