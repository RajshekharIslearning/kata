"""Database persistence operations for Booking records."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.events.models import Event


def reserve_seats_atomic(
    session: Session,
    *,
    event_id: int,
    tickets: int,
    now: datetime,
) -> Event | None:
    """Atomically decrement seats_available if upcoming and enough seats remain."""
    stmt = (
        update(Event)
        .where(
            Event.id == event_id,
            Event.starts_at > now,
            Event.seats_available >= tickets,
        )
        .values(
            seats_available=Event.seats_available - tickets,
            updated_at=now,
        )
        .returning(Event)
    )
    return session.scalars(stmt).first()


def insert_booking(
    session: Session,
    *,
    user_id: int,
    event_id: int,
    tickets: int,
    ticket_price_at_booking: Decimal,
    total_price: Decimal,
    booked_at: datetime,
) -> Booking:
    """Insert a confirmed booking row and flush within the current transaction."""
    booking = Booking(
        user_id=user_id,
        event_id=event_id,
        tickets=tickets,
        ticket_price_at_booking=ticket_price_at_booking,
        total_price=total_price,
        status="confirmed",
        booked_at=booked_at,
    )
    session.add(booking)
    session.flush()
    return booking
