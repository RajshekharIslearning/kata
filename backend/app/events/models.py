"""SQLAlchemy model for the events table."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Event(Base):
    """Ticketed event with capacity and remaining seat inventory."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "event_code ~ '^[A-Z0-9][A-Z0-9_-]{2,29}$'", name="code_format"
        ),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        CheckConstraint("length(btrim(venue)) > 0", name="venue_not_blank"),
        CheckConstraint(
            "category IN ('concert','conference','sports','theatre','other')",
            name="category",
        ),
        CheckConstraint(
            "ticket_price >= 0 AND ticket_price <= 1000000", name="price_range"
        ),
        CheckConstraint("capacity BETWEEN 1 AND 1000000", name="capacity_range"),
        CheckConstraint("seats_available >= 0", name="seats_nonneg"),
        CheckConstraint("seats_available <= capacity", name="seats_le_capacity"),
        Index("ix_events_starts_at", "starts_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    venue: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    seats_available: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
