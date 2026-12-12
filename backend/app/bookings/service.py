"""Application service for booking and cancellation use cases."""

from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.bookings.repository import (
    claim_booking_for_cancellation,
    get_user_booking_with_event,
    insert_booking,
    list_user_bookings,
    reserve_seats_atomic,
    restore_event_seats,
)
from app.bookings.rules import compute_total_price
from app.core.clock import Clock
from app.core.errors import (
    BookingAlreadyCancelled,
    BookingNotFound,
    CancellationWindowClosed,
    EventAlreadyStarted,
    EventNotFound,
    InsufficientSeats,
)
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


def cancel_user_booking(
    session: Session,
    *,
    booking_id: int,
    user_id: int,
    clock: Clock,
) -> tuple[Booking, Event]:
    """Claim a confirmed upcoming booking and restore its seats in one transaction."""
    now = clock.now()
    claimed = claim_booking_for_cancellation(
        session, booking_id=booking_id, user_id=user_id, now=now
    )
    if claimed is None:
        session.rollback()
        row = get_user_booking_with_event(
            session, booking_id=booking_id, user_id=user_id
        )
        if row is None:
            raise BookingNotFound()
        existing_booking, _ = row
        if existing_booking.status == "cancelled":
            raise BookingAlreadyCancelled()
        raise CancellationWindowClosed()

    try:
        event = restore_event_seats(
            session,
            event_id=claimed.event_id,
            tickets=claimed.tickets,
            now=now,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return claimed, event
