"""Injectable UTC clock protocol and implementations."""

from datetime import datetime, timedelta, timezone
from typing import Protocol, runtime_checkable

DEFAULT_FIXED_TIME = datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


@runtime_checkable
class Clock(Protocol):
    """Protocol for obtaining the current UTC datetime."""

    def now(self) -> datetime:
        """Return the current timezone-aware UTC datetime."""
        ...


class SystemClock:
    """Production clock backed by the system UTC clock."""

    def now(self) -> datetime:
        """Return the current system time in UTC."""
        return datetime.now(timezone.utc)


class FixedClock:
    """Deterministic clock for tests that can be advanced explicitly."""

    def __init__(self, initial: datetime | None = None) -> None:
        if initial is None:
            self._current = DEFAULT_FIXED_TIME
            return
        if initial.tzinfo is None or initial.utcoffset() is None:
            raise ValueError(
                "Naive datetimes are not supported; provide a timezone-aware datetime."
            )
        self._current = initial.astimezone(timezone.utc)

    def now(self) -> datetime:
        """Return the clock's current UTC datetime."""
        return self._current

    def advance(self, delta: timedelta) -> None:
        """Move the clock forward by the given timedelta."""
        self._current = self._current + delta


def get_clock() -> Clock:
    """FastAPI dependency returning the production UTC clock."""
    return SystemClock()
