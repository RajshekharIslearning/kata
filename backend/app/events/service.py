"""Application service for event use cases."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.errors import EventAlreadyStarted, EventNotFound, ValidationDomainError
from app.events.models import Event
from app.events.repository import (
    create_event,
    delete_event,
    get_event_by_id,
    save_event_updates,
)
from app.events.schemas import CreateEventRequest, UpdateEventRequest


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
