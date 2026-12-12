"""HTTP routes for ticket bookings."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user
from app.bookings.models import Booking
from app.bookings.rules import can_cancel_booking
from app.bookings.schemas import (
    BookingEventSummary,
    BookingListResponse,
    BookingResponse,
    BookTicketsRequest,
)
from app.bookings.service import (
    book_event_tickets,
    cancel_user_booking,
    get_my_bookings,
)
from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.core.errors import error_response_spec
from app.events.models import Event
from app.users.models import User

router = APIRouter(prefix="/api", tags=["bookings"])


def _to_booking_response(
    booking: Booking, event: Event, *, now: datetime
) -> BookingResponse:
    """Serialize a (Booking, Event) pair with server-computed can_cancel."""
    return BookingResponse(
        id=booking.id,
        tickets=booking.tickets,
        ticket_price_at_booking=booking.ticket_price_at_booking,
        total_price=booking.total_price,
        status=booking.status,
        booked_at=booking.booked_at,
        cancelled_at=booking.cancelled_at,
        can_cancel=can_cancel_booking(
            status=booking.status, starts_at=event.starts_at, now=now
        ),
        event=BookingEventSummary.model_validate(event),
    )


@router.post(
    "/events/{event_id}/book",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingResponse,
    responses={
        401: error_response_spec(
            "Unauthenticated",
            code="UNAUTHENTICATED",
            message="Authentication required.",
        ),
        404: error_response_spec(
            "Event not found",
            code="EVENT_NOT_FOUND",
            message="Event not found.",
        ),
        409: error_response_spec(
            "Event already started or insufficient seats",
            code="INSUFFICIENT_SEATS",
            message="Not enough seats available for this event.",
        ),
        422: error_response_spec(
            "Validation error",
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=[
                {
                    "field": "tickets",
                    "message": "Input should be greater than or equal to 1",
                }
            ],
        ),
    },
)
def book_tickets_route(
    event_id: int,
    payload: BookTicketsRequest,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> BookingResponse:
    """Book tickets for an upcoming event with atomic seat reservation."""
    booking, event = book_event_tickets(
        session,
        user_id=user.id,
        event_id=event_id,
        tickets=payload.tickets,
        clock=clock,
    )
    return _to_booking_response(booking, event, now=clock.now())


@router.get(
    "/bookings/me",
    status_code=status.HTTP_200_OK,
    response_model=BookingListResponse,
    responses={
        401: error_response_spec(
            "Unauthenticated",
            code="UNAUTHENTICATED",
            message="Authentication required.",
        ),
        422: error_response_spec(
            "Invalid pagination",
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=[
                {
                    "field": "page",
                    "message": "Input should be greater than or equal to 1",
                }
            ],
        ),
    },
)
def my_bookings_route(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> BookingListResponse:
    """List the authenticated user's bookings, newest first."""
    rows, total = get_my_bookings(
        session, user_id=user.id, page=page, page_size=page_size
    )
    now = clock.now()
    return BookingListResponse(
        items=[
            _to_booking_response(booking, event, now=now) for booking, event in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post(
    "/bookings/{booking_id}/cancel",
    status_code=status.HTTP_200_OK,
    response_model=BookingResponse,
    responses={
        401: error_response_spec(
            "Unauthenticated",
            code="UNAUTHENTICATED",
            message="Authentication required.",
        ),
        404: error_response_spec(
            "Booking not found",
            code="BOOKING_NOT_FOUND",
            message="Booking not found.",
        ),
        409: error_response_spec(
            "Already cancelled or cancellation window closed",
            code="BOOKING_ALREADY_CANCELLED",
            message="Booking has already been cancelled.",
        ),
    },
)
def cancel_booking_route(
    booking_id: int,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
    clock: Clock = Depends(get_clock),
) -> BookingResponse:
    """Cancel an owned confirmed booking before the event starts."""
    booking, event = cancel_user_booking(
        session, booking_id=booking_id, user_id=user.id, clock=clock
    )
    return _to_booking_response(booking, event, now=clock.now())
