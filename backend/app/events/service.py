"""Application service for event use cases."""

from sqlalchemy.orm import Session

from app.events.models import Event
from app.events.repository import create_event
from app.events.schemas import CreateEventRequest


def create_new_event(session: Session, payload: CreateEventRequest) -> Event:
    """Persist a new event and commit the transaction."""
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
