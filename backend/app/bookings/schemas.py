"""Pydantic schemas for booking requests and responses."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class BookTicketsRequest(BaseModel):
    """Request payload for POST /api/events/{id}/book."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"tickets": 3}]},
    )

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

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "id": 41,
                    "tickets": 3,
                    "ticket_price_at_booking": "1500.00",
                    "total_price": "4500.00",
                    "status": "confirmed",
                    "booked_at": "2026-12-12T08:15:00Z",
                    "cancelled_at": None,
                    "can_cancel": True,
                    "event": {
                        "id": 12,
                        "event_code": "TECH-CONF-2027",
                        "name": "Tech Conf 2027",
                        "venue": "Convention Centre, Ahmedabad",
                        "category": "conference",
                        "starts_at": "2027-03-14T04:00:00Z",
                    },
                }
            ]
        }
    )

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

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "items": [
                        {
                            "id": 41,
                            "tickets": 3,
                            "ticket_price_at_booking": "1500.00",
                            "total_price": "4500.00",
                            "status": "confirmed",
                            "booked_at": "2026-12-12T08:15:00Z",
                            "cancelled_at": None,
                            "can_cancel": True,
                            "event": {
                                "id": 12,
                                "event_code": "TECH-CONF-2027",
                                "name": "Tech Conf 2027",
                                "venue": "Convention Centre, Ahmedabad",
                                "category": "conference",
                                "starts_at": "2027-03-14T04:00:00Z",
                            },
                        }
                    ],
                    "page": 1,
                    "page_size": 20,
                    "total": 1,
                }
            ]
        }
    )

    items: list[BookingResponse]
    page: int
    page_size: int
    total: int
