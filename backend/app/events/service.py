"""Application service for event use cases."""

from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.errors import ValidationDomainError
from app.events.models import Event
from app.events.repository import create_event
from app.events.schemas import CreateEventRequest


def create_new_event(
    session: Session,
    payload: CreateEventRequest,
    *,
    clock: Clock,
) -> Event:
    """Validate future start time, persist a new event, and commit."""
    if payload.starts_at <= clock.now():
        raise ValidationDomainError(
            details=[
                {
                    "field": "starts_at",
                    "message": "Event start time must be in the future.",
                }
            ]
        )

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
