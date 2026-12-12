"""Integration tests for booking cancellation core (TC-CANCEL-001..004, 007, 008, 010, 011)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.core.clock import FixedClock, get_clock
from app.core.config import Settings
from app.core.database import get_session
from app.core.security import create_access_token, hash_password
from app.events.models import Event
from app.main import create_app
from app.users.models import User


def _make_client(db_session: Session, fixed_clock: FixedClock) -> TestClient:
    """Build a TestClient with overridden database session and injectable clock."""
    application = create_app()
    application.dependency_overrides[get_session] = lambda: db_session
    application.dependency_overrides[get_clock] = lambda: fixed_clock
    return TestClient(application)


def _create_user(
    db_session: Session, *, email: str, role: str = "user"
) -> User:
    """Insert a user or admin directly into PostgreSQL for test setup."""
    user = User(
        name="Test Account",
        email=email,
        password_hash=hash_password("SecurePass123"),
        role=role,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _create_event(
    db_session: Session,
    *,
    event_code: str = "CAN-101",
    capacity: int = 20,
    seats_available: int = 20,
) -> Event:
    """Insert an upcoming event directly into PostgreSQL."""
    event = Event(
        event_code=event_code,
        name="Cancellable Event",
        venue="Main Hall",
        category="concert",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("100.00"),
        capacity=capacity,
        seats_available=seats_available,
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


def test_owner_cancels_booking_restores_seats_and_persists_history(
    db_session: Session,
) -> None:
    """Verify POST /api/bookings/{id}/cancel marks cancelled, sets cancelled_at, restores seats.

    Covers: FR-BOOK-006, FR-BOOK-007, INV-1, TC-CANCEL-001, TC-CANCEL-008, SRS §12.5.4.
    """
    now = datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    clock = FixedClock(now)
    client = _make_client(db_session, clock)
    owner = _create_user(db_session, email="owner@example.com")
    event = _create_event(db_session, capacity=10, seats_available=10)
    headers = _auth_headers(owner, clock)

    booked = client.post(
        f"/api/events/{event.id}/book", json={"tickets": 4}, headers=headers
    )
    assert booked.status_code == 201
    booking_id = booked.json()["id"]

    cancelled = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    body = cancelled.json()
    assert body["id"] == booking_id
    assert body["status"] == "cancelled"
    assert datetime.fromisoformat(body["cancelled_at"]) == now
    assert body["can_cancel"] is False

    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event is not None
    assert persisted_event.seats_available == 10
    assert 0 <= persisted_event.seats_available <= persisted_event.capacity

    persisted_booking = db_session.get(Booking, booking_id)
    assert persisted_booking is not None
    assert persisted_booking.status == "cancelled"
    assert persisted_booking.cancelled_at == now


def test_cancel_other_users_unknown_or_unauthenticated_booking(
    db_session: Session,
) -> None:
    """Verify non-owner (including admin) and unknown get 404, unauthenticated gets 401.

    Covers: FR-BOOK-006, TC-CANCEL-002, TC-CANCEL-003, TC-CANCEL-007.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    owner = _create_user(db_session, email="owner@example.com")
    other = _create_user(db_session, email="other@example.com")
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    event = _create_event(db_session, capacity=10, seats_available=10)

    booked = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 3},
        headers=_auth_headers(owner, clock),
    )
    assert booked.status_code == 201
    booking_id = booked.json()["id"]

    unauth = client.post(f"/api/bookings/{booking_id}/cancel")
    assert unauth.status_code == 401

    other_resp = client.post(
        f"/api/bookings/{booking_id}/cancel", headers=_auth_headers(other, clock)
    )
    assert other_resp.status_code == 404
    assert other_resp.json()["error"]["code"] == "BOOKING_NOT_FOUND"

    admin_resp = client.post(
        f"/api/bookings/{booking_id}/cancel", headers=_auth_headers(admin, clock)
    )
    assert admin_resp.status_code == 404
    assert admin_resp.json()["error"]["code"] == "BOOKING_NOT_FOUND"

    unknown_resp = client.post(
        "/api/bookings/999999/cancel", headers=_auth_headers(owner, clock)
    )
    assert unknown_resp.status_code == 404
    assert unknown_resp.json()["error"]["code"] == "BOOKING_NOT_FOUND"

    db_session.expire_all()
    assert db_session.get(Event, event.id).seats_available == 7
    assert db_session.get(Booking, booking_id).status == "confirmed"


def test_double_cancel_returns_409_and_restores_seats_once(
    db_session: Session,
) -> None:
    """Verify cancelling an already-cancelled booking returns 409 without double restore.

    Covers: FR-BOOK-006, FR-BOOK-007, TC-CANCEL-004.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    owner = _create_user(db_session, email="twice@example.com")
    headers = _auth_headers(owner, clock)
    event = _create_event(db_session, capacity=10, seats_available=10)

    booked = client.post(
        f"/api/events/{event.id}/book", json={"tickets": 4}, headers=headers
    )
    booking_id = booked.json()["id"]

    first_cancel = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert first_cancel.status_code == 200

    second_cancel = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert second_cancel.status_code == 409
    assert second_cancel.json()["error"]["code"] == "BOOKING_ALREADY_CANCELLED"

    db_session.expire_all()
    assert db_session.get(Event, event.id).seats_available == 10


def test_cancel_then_rebook_by_same_and_another_user_maintains_invariant(
    db_session: Session,
) -> None:
    """Verify freed seats from cancellation can be booked by the same or another user.

    Covers: FR-BOOK-006, FR-BOOK-007, INV-2, TC-CANCEL-010, TC-CANCEL-011.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    alice = _create_user(db_session, email="alice@example.com")
    bob = _create_user(db_session, email="bob@example.com")
    event = _create_event(db_session, capacity=5, seats_available=5)

    b1 = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 5},
        headers=_auth_headers(alice, clock),
    )
    assert b1.status_code == 201

    c1 = client.post(
        f"/api/bookings/{b1.json()['id']}/cancel",
        headers=_auth_headers(alice, clock),
    )
    assert c1.status_code == 200

    rebook_alice = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 2},
        headers=_auth_headers(alice, clock),
    )
    assert rebook_alice.status_code == 201

    book_bob = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 3},
        headers=_auth_headers(bob, clock),
    )
    assert book_bob.status_code == 201

    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event is not None
    confirmed_sum = db_session.execute(
        select(func.coalesce(func.sum(Booking.tickets), 0)).where(
            Booking.event_id == event.id, Booking.status == "confirmed"
        )
    ).scalar_one()
    assert persisted_event.seats_available == 0
    assert persisted_event.capacity == persisted_event.seats_available + confirmed_sum
