"""SQLAlchemy model for the bookings table."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Booking(Base):
    """Ticket reservation with immutable price snapshot and cancellation state."""

    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    tickets: Mapped[int] = mapped_column(Integer, nullable=False)
    ticket_price_at_booking: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    total_price: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="confirmed"
    )
    booked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint("tickets >= 1", name="tickets_positive"),
        CheckConstraint("ticket_price_at_booking >= 0", name="unit_price_nonneg"),
        CheckConstraint(
            "total_price = ticket_price_at_booking * tickets", name="total_matches"
        ),
        CheckConstraint("status IN ('confirmed','cancelled')", name="status"),
        CheckConstraint(
            "(status = 'cancelled') = (cancelled_at IS NOT NULL)",
            name="cancelled_at_consistent",
        ),
        Index("ix_bookings_user_id_booked_at", user_id, booked_at.desc()),
        Index("ix_bookings_event_id", event_id),
    )
