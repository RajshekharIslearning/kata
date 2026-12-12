"""Database persistence operations for Event records."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.events.models import Event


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
    session.flush()
    return event
