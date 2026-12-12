"""Integration tests for cancellation time boundaries and rollback (TC-CANCEL-005, 006, 009)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.core.clock import FixedClock, get_clock
from app.core.config import Settings
from app.core.database import get_session
from app.core.security import create_access_token, hash_password
from app.events.models import Event
from app.main import create_app
from app.users.models import User


def _make_client(
    db_session: Session,
    fixed_clock: FixedClock,
    *,
    raise_server_exceptions: bool = True,
) -> TestClient:
    """Build a TestClient with overridden database session and injectable clock."""
    application = create_app()
    application.dependency_overrides[get_session] = lambda: db_session
    application.dependency_overrides[get_clock] = lambda: fixed_clock
    return TestClient(application, raise_server_exceptions=raise_server_exceptions)


def _create_user(db_session: Session, *, email: str = "user@example.com") -> User:
    """Insert a regular user directly into PostgreSQL for test setup."""
    user = User(
        name="Test User",
        email=email,
        password_hash=hash_password("SecurePass123"),
        role="user",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _create_event(
    db_session: Session,
    *,
    event_code: str = "BOUND-1",
    starts_at: datetime,
) -> Event:
    """Insert an event directly into PostgreSQL."""
    event = Event(
        event_code=event_code,
        name="Boundary Event",
        venue="Main Hall",
        category="conference",
        starts_at=starts_at,
        ticket_price=Decimal("100.00"),
        capacity=10,
        seats_available=10,
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def _auth_headers(user: User, clock: FixedClock) -> dict[str, str]:
    """Mint a Bearer token header for the given user using the injected clock."""
    token = create_access_token(
        subject=str(user.id),
        secret=Settings().JWT_SECRET,
        now=clock.now(),
        expires_minutes=60,
    )
    return {"Authorization": f"Bearer {token}"}


def test_cancel_after_event_started_returns_409_window_closed(
    db_session: Session,
) -> None:
    """Verify cancelling after event.starts_at returns 409 CANCELLATION_WINDOW_CLOSED.

    Covers: FR-BOOK-006, BR-CAN-02, TC-CANCEL-005.
    """
    clock = FixedClock(datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(
        db_session,
        event_code="PAST-CAN",
        starts_at=datetime(2030, 1, 1, 10, 30, 0, tzinfo=timezone.utc),
    )

    booked = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 2},
        headers=_auth_headers(user, clock),
    )
    assert booked.status_code == 201
    booking_id = booked.json()["id"]

    clock.advance(timedelta(minutes=31))
    resp = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=_auth_headers(user, clock),
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CANCELLATION_WINDOW_CLOSED"

    db_session.expire_all()
    assert db_session.get(Booking, booking_id).status == "confirmed"
    assert db_session.get(Event, event.id).seats_available == 8


def test_cancel_at_exact_event_start_time_returns_409_window_closed(
    db_session: Session,
) -> None:
    """Verify cancelling at starts_at == clock.now() is rejected with 409.

    Covers: FR-BOOK-006, BR-CAN-02, TC-CANCEL-006.
    """
    clock = FixedClock(datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(
        db_session,
        event_code="EXACT-CAN",
        starts_at=datetime(2030, 1, 1, 10, 30, 0, tzinfo=timezone.utc),
    )

    booked = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 2},
        headers=_auth_headers(user, clock),
    )
    assert booked.status_code == 201
    booking_id = booked.json()["id"]

    clock.advance(timedelta(minutes=30))
    resp = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=_auth_headers(user, clock),
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CANCELLATION_WINDOW_CLOSED"

    db_session.expire_all()
    assert db_session.get(Booking, booking_id).status == "confirmed"
    assert db_session.get(Event, event.id).seats_available == 8


def test_cancel_failure_during_seat_restore_rolls_back_booking_status(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify an error during seat restoration rolls back the cancelled claim.

    Covers: FR-BOOK-007, BR-CAN-06, NFR-REL-01, TC-CANCEL-009.
    """
    clock = FixedClock(datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock, raise_server_exceptions=False)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)
    event = _create_event(
        db_session,
        event_code="ROLL-CAN",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
    )

    booked = client.post(
        f"/api/events/{event.id}/book", json={"tickets": 3}, headers=headers
    )
    assert booked.status_code == 201
    booking_id = booked.json()["id"]

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Simulated seat restore failure")

    monkeypatch.setattr("app.bookings.service.restore_event_seats", _boom)

    resp = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "INTERNAL_ERROR"

    db_session.expire_all()
    persisted_booking = db_session.get(Booking, booking_id)
    assert persisted_booking is not None
    assert persisted_booking.status == "confirmed"
    assert persisted_booking.cancelled_at is None
    assert db_session.get(Event, event.id).seats_available == 7
