"""Pydantic schemas for event requests and responses."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

EventCategory = Literal["concert", "conference", "sports", "theatre", "other"]


class _EventFieldsBase(BaseModel):
    """Shared validated fields for event creation and full-replacement update."""

    model_config = ConfigDict(extra="forbid")

    event_code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{2,29}$")
    name: str = Field(min_length=1, max_length=150)
    venue: str = Field(min_length=1, max_length=200)
    category: EventCategory
    starts_at: datetime
    ticket_price: Decimal

    @field_validator("event_code", mode="before")
    @classmethod
    def normalize_event_code(cls, value: object) -> object:
        """Trim surrounding whitespace and uppercase event_code."""
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("name", "venue", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim surrounding whitespace from text fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("starts_at", mode="after")
    @classmethod
    def validate_starts_at_timezone(cls, value: datetime) -> datetime:
        """Require a timezone-aware datetime."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("starts_at must include a timezone offset.")
        return value

    @field_validator("ticket_price", mode="after")
    @classmethod
    def validate_ticket_price(cls, value: Decimal) -> Decimal:
        """Require a finite non-negative Decimal <= 1,000,000 with <= 2 decimal places."""
        if not value.is_finite():
            raise ValueError("ticket_price must be a finite number.")
        if value < Decimal("0") or value > Decimal("1000000"):
            raise ValueError("ticket_price must be between 0.00 and 1000000.00.")
        exponent = value.as_tuple().exponent
        if isinstance(exponent, int) and exponent < -2:
            raise ValueError("ticket_price must have at most 2 decimal places.")
        return value


class CreateEventRequest(_EventFieldsBase):
    """Request payload for POST /api/events."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "event_code": "TECH-CONF-2027",
                    "name": "Tech Conf 2027",
                    "venue": "Convention Centre, Ahmedabad",
                    "category": "conference",
                    "starts_at": "2027-03-14T09:30:00+05:30",
                    "ticket_price": "1500.00",
                    "capacity": 200,
                }
            ]
        },
    )

    capacity: StrictInt = Field(ge=1, le=1_000_000)


class UpdateEventRequest(_EventFieldsBase):
    """Request payload for PUT /api/events/{id} (inventory fields excluded)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "event_code": "TECH-CONF-2027",
                    "name": "Tech Conf 2027 (Updated)",
                    "venue": "Convention Centre, Ahmedabad",
                    "category": "conference",
                    "starts_at": "2027-03-14T10:00:00+05:30",
                    "ticket_price": "1750.00",
                }
            ]
        },
    )


class AddSeatsRequest(BaseModel):
    """Request payload for POST /api/events/{id}/add-seats."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"seats": 50}]},
    )

    seats: StrictInt = Field(ge=1, le=100_000)


class EventResponse(BaseModel):
    """Public event representation matching SRS §16.2."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 12,
                    "event_code": "TECH-CONF-2027",
                    "name": "Tech Conf 2027",
                    "venue": "Convention Centre, Ahmedabad",
                    "category": "conference",
                    "starts_at": "2027-03-14T04:00:00Z",
                    "ticket_price": "1500.00",
                    "capacity": 200,
                    "seats_available": 143,
                }
            ]
        },
    )

    id: int
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    capacity: int
    seats_available: int


class EventListResponse(BaseModel):
    """Paginated list of events matching SRS §16.1."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "items": [
                        {
                            "id": 12,
                            "event_code": "TECH-CONF-2027",
                            "name": "Tech Conf 2027",
                            "venue": "Convention Centre, Ahmedabad",
                            "category": "conference",
                            "starts_at": "2027-03-14T04:00:00Z",
                            "ticket_price": "1500.00",
                            "capacity": 200,
                            "seats_available": 143,
                        }
                    ],
                    "page": 1,
                    "page_size": 20,
                    "total": 1,
                }
            ]
        }
    )

    items: list[EventResponse]
    page: int
    page_size: int
    total: int
