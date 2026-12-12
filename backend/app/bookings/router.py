"""HTTP routes for ticket bookings."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user
from app.bookings.rules import can_cancel_booking
from app.bookings.schemas import (
    BookingEventSummary,
    BookingResponse,
    BookTicketsRequest,
)
from app.bookings.service import book_event_tickets
from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.users.models import User

router = APIRouter(prefix="/api", tags=["bookings"])


@router.post(
    "/events/{event_id}/book",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingResponse,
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
    return BookingResponse(
        id=booking.id,
        tickets=booking.tickets,
        ticket_price_at_booking=booking.ticket_price_at_booking,
        total_price=booking.total_price,
        status=booking.status,
        booked_at=booking.booked_at,
        cancelled_at=booking.cancelled_at,
        can_cancel=can_cancel_booking(
            status=booking.status, starts_at=event.starts_at, now=clock.now()
        ),
        event=BookingEventSummary.model_validate(event),
    )
