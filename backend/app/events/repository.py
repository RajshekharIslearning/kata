"""Database persistence operations for Event records."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import EventCodeExists, EventHasBookings
from app.events.models import Event


def _flush_event_or_map_conflict(session: Session, event_code: str) -> None:
    """Flush pending Event changes, mapping uq_events_event_code to 409."""
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        diag = getattr(exc.orig, "diag", None)
        if getattr(diag, "constraint_name", None) == "uq_events_event_code":
            raise EventCodeExists(event_code) from exc
        raise


def get_event_by_id(session: Session, event_id: int) -> Event | None:
    """Fetch an event by primary key, or return None."""
    return session.get(Event, event_id)


def create_event(
    session: Session,
    *,
    event_code: str,
    name: str,
    venue: str,
    category: str,
    starts_at: datetime,
    ticket_price: Decimal,
    capacity: int,
) -> Event:
    """Insert a new event with seats_available initialized to capacity."""
    event = Event(
        event_code=event_code,
        name=name,
        venue=venue,
        category=category,
        starts_at=starts_at,
        ticket_price=ticket_price,
        capacity=capacity,
        seats_available=capacity,
    )
    session.add(event)
    _flush_event_or_map_conflict(session, event_code)
    return event


def delete_event(session: Session, event_id: int) -> bool:
    """Delete an event by ID, mapping fk_bookings_event_id_events to 409."""
    try:
        result = session.execute(delete(Event).where(Event.id == event_id))
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        diag = getattr(exc.orig, "diag", None)
        if getattr(diag, "constraint_name", None) == "fk_bookings_event_id_events":
            raise EventHasBookings() from exc
        raise
    return bool(result.rowcount)


def add_seats_atomic(
    session: Session,
    *,
    event_id: int,
    seats: int,
    now: datetime,
) -> Event | None:
    """Atomically increment capacity and seats_available if upcoming and within limit."""
    stmt = (
        update(Event)
        .where(
            Event.id == event_id,
            Event.starts_at > now,
            Event.capacity + seats <= 1_000_000,
        )
        .values(
            capacity=Event.capacity + seats,
            seats_available=Event.seats_available + seats,
            updated_at=now,
        )
        .returning(Event)
    )
    return session.scalars(stmt).first()


def list_upcoming_events(
    session: Session,
    *,
    now: datetime,
    page: int,
    page_size: int,
) -> tuple[list[Event], int]:
    """Return paginated upcoming events (starts_at > now) ordered by starts_at, id."""
    condition = Event.starts_at > now
    total = session.scalar(select(func.count(Event.id)).where(condition)) or 0
    offset = (page - 1) * page_size
    items = list(
        session.scalars(
            select(Event)
            .where(condition)
            .order_by(Event.starts_at.asc(), Event.id.asc())
            .offset(offset)
            .limit(page_size)
        )
    )
    return items, total


def save_event_updates(
    session: Session,
    event: Event,
    *,
    event_code: str,
    name: str,
    venue: str,
    category: str,
    starts_at: datetime,
    ticket_price: Decimal,
) -> Event:
    """Apply full-replacement editable fields to an existing event."""
    event.event_code = event_code
    event.name = name
    event.venue = venue
    event.category = category
    event.starts_at = starts_at
    event.ticket_price = ticket_price
    _flush_event_or_map_conflict(session, event_code)
    return event


def delete_event(session: Session, event_id: int) -> bool:
    """Delete an event by ID, mapping fk_bookings_event_id_events to 409."""
    try:
        result = session.execute(delete(Event).where(Event.id == event_id))
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        diag = getattr(exc.orig, "diag", None)
        if getattr(diag, "constraint_name", None) == "fk_bookings_event_id_events":
            raise EventHasBookings() from exc
        raise
    return bool(result.rowcount)


def add_seats_atomic(
    session: Session,
    *,
    event_id: int,
    seats: int,
    now: datetime,
) -> Event | None:
    """Atomically increment capacity and seats_available if upcoming and within limit."""
    stmt = (
        update(Event)
        .where(
            Event.id == event_id,
            Event.starts_at > now,
            Event.capacity + seats <= 1_000_000,
        )
        .values(
            capacity=Event.capacity + seats,
            seats_available=Event.seats_available + seats,
            updated_at=now,
        )
        .returning(Event)
    )
    return session.scalars(stmt).first()


def list_upcoming_events(
    session: Session,
    *,
    now: datetime,
    page: int,
    page_size: int,
) -> tuple[list[Event], int]:
    """Return paginated upcoming events (starts_at > now) ordered by starts_at, id."""
    condition = Event.starts_at > now
    total = session.scalar(select(func.count(Event.id)).where(condition)) or 0
    offset = (page - 1) * page_size
    items = list(
        session.scalars(
            select(Event)
            .where(condition)
            .order_by(Event.starts_at.asc(), Event.id.asc())
            .offset(offset)
            .limit(page_size)
        )
    )
    return items, total
