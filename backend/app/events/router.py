"""HTTP routes for event management."""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user, require_admin
from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.events.schemas import (
    AddSeatsRequest,
    CreateEventRequest,
    EventCategory,
    EventListResponse,
    EventResponse,
    UpdateEventRequest,
)
from app.events.service import (
    add_event_seats,
    create_new_event,
    delete_existing_event,
    get_upcoming_events,
    search_events,
    update_existing_event,
)

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=EventListResponse,
    dependencies=[Depends(current_user)],
)
def list_events_route(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventListResponse:
    """List upcoming events ordered by start time ascending."""
    items, total = get_upcoming_events(
        session, clock=clock, page=page, page_size=page_size
    )
    return EventListResponse(
        items=[EventResponse.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/search",
    status_code=status.HTTP_200_OK,
    response_model=EventListResponse,
    dependencies=[Depends(current_user)],
)
def search_events_route(
    name: str | None = Query(default=None, max_length=150),
    venue: str | None = Query(default=None, max_length=200),
    category: EventCategory | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventListResponse:
    """Search upcoming events with optional AND-combined filters."""
    items, total = search_events(
        session,
        clock=clock,
        name=name,
        venue=venue,
        category=category,
        date_from=date_from,
        date_to=date_to,
        min_price=min_price,
        max_price=max_price,
        page=page,
        page_size=page_size,
    )
    return EventListResponse(
        items=[EventResponse.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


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


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=EventListResponse,
    dependencies=[Depends(current_user)],
)
def list_events_route(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventListResponse:
    """List upcoming events ordered by start time ascending."""
    items, total = get_upcoming_events(
        session, clock=clock, page=page, page_size=page_size
    )
    return EventListResponse(
        items=[EventResponse.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/search",
    status_code=status.HTTP_200_OK,
    response_model=EventListResponse,
    dependencies=[Depends(current_user)],
)
def search_events_route(
    name: str | None = Query(default=None, max_length=150),
    venue: str | None = Query(default=None, max_length=200),
    category: EventCategory | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> EventListResponse:
    """Search upcoming events with optional AND-combined filters."""
    items, total = search_events(
        session,
        clock=clock,
        name=name,
        venue=venue,
        category=category,
        date_from=date_from,
        date_to=date_to,
        min_price=min_price,
        max_price=max_price,
        page=page,
        page_size=page_size,
    )
    return EventListResponse(
        items=[EventResponse.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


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
