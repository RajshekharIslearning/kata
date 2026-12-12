"""HTTP routes for event management."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.events.schemas import CreateEventRequest, EventResponse
from app.events.service import create_new_event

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
