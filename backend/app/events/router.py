"""HTTP routes for event management."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.events.schemas import (
    AddSeatsRequest,
    CreateEventRequest,
    EventResponse,
    UpdateEventRequest,
)
from app.events.service import (
    add_event_seats,
    create_new_event,
    delete_existing_event,
    update_existing_event,
)

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=EventResponse,
    dependencies=[Depends(require_admin)],
)
def create_event_route(
    payload: CreateEventRequest,
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventResponse:
    """Create a new event (admin only)."""
    event = create_new_event(session, payload, clock=clock)
    return EventResponse.model_validate(event)


@router.put(
    "/{event_id}",
    status_code=status.HTTP_200_OK,
    response_model=EventResponse,
    dependencies=[Depends(require_admin)],
)
def update_event_route(
    event_id: int,
    payload: UpdateEventRequest,
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventResponse:
    """Update an upcoming event's details (admin only)."""
    event = update_existing_event(session, event_id, payload, clock=clock)
    return EventResponse.model_validate(event)


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_event_route(
    event_id: int,
    session: Session = Depends(get_session),
) -> Response:
    """Delete an event with no bookings (admin only)."""
    delete_existing_event(session, event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{event_id}/add-seats",
    status_code=status.HTTP_200_OK,
    response_model=EventResponse,
    dependencies=[Depends(require_admin)],
)
def add_seats_route(
    event_id: int,
    payload: AddSeatsRequest,
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventResponse:
    """Add seats to an upcoming event (admin only)."""
    event = add_event_seats(session, event_id, payload, clock=clock)
    return EventResponse.model_validate(event)
