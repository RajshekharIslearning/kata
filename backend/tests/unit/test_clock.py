"""Unit tests for injectable UTC clock implementations."""

from datetime import datetime, timedelta, timezone

import pytest


def test_system_clock_returns_utc_datetime() -> None:
    """Verify SystemClock.now() returns a timezone-aware UTC datetime.

    Covers: §12.4 Time handling, NFR-TEST-01.
    """
    from app.core.clock import Clock, SystemClock

    clock = SystemClock()
    before = datetime.now(timezone.utc)
    current = clock.now()
    after = datetime.now(timezone.utc)

    assert isinstance(clock, Clock)
    assert current.tzinfo == timezone.utc
    assert before <= current <= after


def test_fixed_clock_default_and_advance() -> None:
    """Verify FixedClock returns its configured UTC instant and advances cleanly.

    Covers: §12.4 Time handling, §19.3 Test infrastructure, NFR-TEST-01.
    """
    from app.core.clock import Clock, FixedClock

    clock = FixedClock()

    assert isinstance(clock, Clock)
    assert clock.now() == datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    clock.advance(timedelta(minutes=30))
    assert clock.now() == datetime(2030, 1, 1, 0, 30, 0, tzinfo=timezone.utc)


def test_fixed_clock_normalizes_offset_to_utc() -> None:
    """Verify FixedClock converts non-UTC aware datetimes to UTC.

    Covers: §12.4 Time handling.
    """
    from app.core.clock import FixedClock

    ist = timezone(timedelta(hours=5, minutes=30))
    dt_ist = datetime(2027, 3, 14, 15, 0, 0, tzinfo=ist)
    clock = FixedClock(dt_ist)

    now = clock.now()
    assert now.tzinfo == timezone.utc
    assert now == datetime(2027, 3, 14, 9, 30, 0, tzinfo=timezone.utc)


def test_fixed_clock_rejects_naive_datetime() -> None:
    """Verify FixedClock rejects naive datetimes without timezone info.

    Covers: §12.4 Time handling.
    """
    from app.core.clock import FixedClock

    naive_dt = datetime(2030, 1, 1, 12, 0, 0)
    with pytest.raises(ValueError):
        FixedClock(naive_dt)


def test_get_clock_returns_system_clock() -> None:
    """Verify get_clock dependency returns a SystemClock instance.

    Covers: §12.4 Time handling, §13.1 Layout.
    """
    from app.core.clock import SystemClock, get_clock

    clock = get_clock()
    assert isinstance(clock, SystemClock)
