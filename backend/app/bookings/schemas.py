"""Pydantic schemas for booking requests and responses."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class BookTicketsRequest(BaseModel):
    """Request payload for POST /api/events/{id}/book."""

    model_config = ConfigDict(extra="forbid")

    tickets: StrictInt = Field(ge=1)


class BookingEventSummary(BaseModel):
    """Event summary embedded in BookingResponse (SRS §16.2)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime


class BookingResponse(BaseModel):
    """Public booking representation matching SRS §16.2."""

    id: int
    tickets: int
    ticket_price_at_booking: Decimal
    total_price: Decimal
    status: str
    booked_at: datetime
    cancelled_at: datetime | None
    can_cancel: bool
    event: BookingEventSummary


class BookingListResponse(BaseModel):
    """Paginated list of bookings matching SRS §16.1."""

    items: list[BookingResponse]
    page: int
    page_size: int
    total: int
