"""Pydantic schemas for event requests and responses."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator


class CreateEventRequest(BaseModel):
    """Request payload for POST /api/events."""

    model_config = ConfigDict(extra="forbid")

    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    capacity: int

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


class EventResponse(BaseModel):
    """Public event representation matching SRS §16.2."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    capacity: int
    seats_available: int
