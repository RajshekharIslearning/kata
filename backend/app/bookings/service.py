"""Application service for booking and cancellation use cases."""

from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.bookings.repository import (
    insert_booking,
    list_user_bookings,
    reserve_seats_atomic,
)
from app.bookings.rules import compute_total_price
from app.core.clock import Clock
from app.core.errors import EventAlreadyStarted, EventNotFound, InsufficientSeats
from app.events.models import Event
from app.events.repository import get_event_by_id


def book_event_tickets(
    session: Session,
    *,
    user_id: int,
    event_id: int,
    tickets: int,
    clock: Clock,
) -> tuple[Booking, Event]:
    """Reserve seats atomically and create a confirmed booking in one transaction."""
    now = clock.now()
    reserved_event = reserve_seats_atomic(
        session, event_id=event_id, tickets=tickets, now=now
    )
    if reserved_event is None:
        session.rollback()
        event = get_event_by_id(session, event_id)
        if event is None:
            raise EventNotFound()
        if event.starts_at <= now:
            raise EventAlreadyStarted()
        raise InsufficientSeats()

    total_price = compute_total_price(reserved_event.ticket_price, tickets)
    try:
        booking = insert_booking(
            session,
            user_id=user_id,
            event_id=event_id,
            tickets=tickets,
            ticket_price_at_booking=reserved_event.ticket_price,
            total_price=total_price,
            booked_at=now,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return booking, reserved_event


def get_my_bookings(
    session: Session,
    *,
    user_id: int,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Booking, Event]], int]:
    """Return paginated bookings belonging to the authenticated user."""
    return list_user_bookings(
        session, user_id=user_id, page=page, page_size=page_size
    )
