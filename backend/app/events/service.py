"""Application service for event use cases."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.errors import (
    CapacityLimitExceeded,
    EventAlreadyStarted,
    EventNotFound,
    ValidationDomainError,
)
from app.events.models import Event
from app.events.repository import (
    add_seats_atomic,
    create_event,
    delete_event,
    get_event_by_id,
    list_upcoming_events,
    save_event_updates,
)
from app.events.schemas import AddSeatsRequest, CreateEventRequest, UpdateEventRequest


def _validate_future_starts_at(starts_at: datetime, clock: Clock) -> None:
    """Ensure event start time is strictly in the future relative to clock."""
    if starts_at <= clock.now():
        raise ValidationDomainError(
            details=[
                {
                    "field": "starts_at",
                    "message": "Event start time must be in the future.",
                }
            ]
        )


def create_new_event(
    session: Session,
    payload: CreateEventRequest,
    *,
    clock: Clock,
) -> Event:
    """Validate future start time, persist a new event, and commit."""
    _validate_future_starts_at(payload.starts_at, clock)
    event = create_event(
        session,
        event_code=payload.event_code,
        name=payload.name,
        venue=payload.venue,
        category=payload.category,
        starts_at=payload.starts_at,
        ticket_price=payload.ticket_price,
        capacity=payload.capacity,
    )
    session.commit()
    session.refresh(event)
    return event


def update_existing_event(
    session: Session,
    event_id: int,
    payload: UpdateEventRequest,
    *,
    clock: Clock,
) -> Event:
    """Update an upcoming event's editable details without modifying inventory."""
    event = get_event_by_id(session, event_id)
    if event is None:
        raise EventNotFound()
    if event.starts_at <= clock.now():
        raise EventAlreadyStarted()
    _validate_future_starts_at(payload.starts_at, clock)

    updated = save_event_updates(
        session,
        event,
        event_code=payload.event_code,
        name=payload.name,
        venue=payload.venue,
        category=payload.category,
        starts_at=payload.starts_at,
        ticket_price=payload.ticket_price,
    )
    session.commit()
    session.refresh(updated)
    return updated


def delete_existing_event(session: Session, event_id: int) -> None:
    """Delete an event that has no bookings, or raise 404/409."""
    if not delete_event(session, event_id):
        raise EventNotFound()
    session.commit()


def add_event_seats(
    session: Session,
    event_id: int,
    payload: AddSeatsRequest,
    *,
    clock: Clock,
) -> Event:
    """Atomically add seats to an upcoming event, diagnosing 0-row outcomes."""
    now = clock.now()
    updated = add_seats_atomic(
        session, event_id=event_id, seats=payload.seats, now=now
    )
    if updated is None:
        event = get_event_by_id(session, event_id)
        if event is None:
            raise EventNotFound()
        if event.starts_at <= now:
            raise EventAlreadyStarted()
        raise CapacityLimitExceeded()

    session.commit()
    return updated


def get_upcoming_events(
    session: Session,
    *,
    clock: Clock,
    page: int,
    page_size: int,
) -> tuple[list[Event], int]:
    """Return a page of upcoming events and the total upcoming count."""
    return list_upcoming_events(
        session, now=clock.now(), page=page, page_size=page_size
    )
