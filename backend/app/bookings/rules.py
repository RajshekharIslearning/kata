"""Pure domain rules for bookings."""

from datetime import datetime
from decimal import Decimal


def compute_total_price(unit_price: Decimal, tickets: int) -> Decimal:
    """Compute exact total booking price from unit price and ticket count."""
    return unit_price * tickets


def can_cancel_booking(*, status: str, starts_at: datetime, now: datetime) -> bool:
    """Return True if a booking is confirmed and its event has not yet started."""
    return status == "confirmed" and starts_at > now
