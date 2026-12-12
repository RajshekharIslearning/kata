"""Integration tests for admin event deletion (TC-EVENT-033..037)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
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


def _create_user(db_session: Session, *, email: str, role: str) -> User:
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


def _create_event(db_session: Session, *, event_code: str = "DEL-101") -> Event:
    """Insert an event directly into PostgreSQL for deletion tests."""
    event = Event(
        event_code=event_code,
        name="Deletable Event",
        venue="Test Venue",
        category="other",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("100.00"),
        capacity=50,
        seats_available=50,
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def _create_booking(
    db_session: Session, *, user_id: int, event_id: int, status: str
) -> Booking:
    """Insert a confirmed or cancelled booking directly into PostgreSQL."""
    cancelled_at = (
        datetime(2030, 1, 1, 1, 0, 0, tzinfo=timezone.utc)
        if status == "cancelled"
        else None
    )
    booking = Booking(
        user_id=user_id,
        event_id=event_id,
        tickets=1,
        ticket_price_at_booking=Decimal("100.00"),
        total_price=Decimal("100.00"),
        status=status,
        cancelled_at=cancelled_at,
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)
    return booking


def _auth_headers(user: User, clock: FixedClock) -> dict[str, str]:
    """Mint a Bearer token header for the given user using the injected clock."""
    token = create_access_token(
        subject=str(user.id),
        secret=Settings().JWT_SECRET,
        now=clock.now(),
        expires_minutes=60,
    )
    return {"Authorization": f"Bearer {token}"}


def test_delete_event_without_bookings_returns_204_and_removes_row(
    db_session: Session,
) -> None:
    """Verify admin DELETE /api/events/{id} removes an unbooked event and returns 204.

    Covers: FR-EVENT-006, TC-EVENT-033, SRS §16.4 #7.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    event = _create_event(db_session)

    response = client.delete(
        f"/api/events/{event.id}",
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 204
    assert response.content == b""

    db_session.expire_all()
    assert db_session.get(Event, event.id) is None


def test_delete_event_with_confirmed_booking_returns_409_event_has_bookings(
    db_session: Session,
) -> None:
    """Verify deleting an event with a confirmed booking returns 409 EVENT_HAS_BOOKINGS.

    Covers: FR-EVENT-006, BR-EVT-08, TC-EVENT-034.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    buyer = _create_user(db_session, email="buyer@example.com", role="user")
    event = _create_event(db_session)
    booking = _create_booking(
        db_session, user_id=buyer.id, event_id=event.id, status="confirmed"
    )

    response = client.delete(
        f"/api/events/{event.id}",
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_HAS_BOOKINGS"

    db_session.expire_all()
    assert db_session.get(Event, event.id) is not None
    assert db_session.execute(
        select(Booking).where(Booking.id == booking.id)
    ).scalar_one_or_none() is not None


def test_delete_event_with_only_cancelled_booking_returns_409_event_has_bookings(
    db_session: Session,
) -> None:
    """Verify deleting an event with only cancelled bookings is blocked with 409.

    Covers: FR-EVENT-006, BR-EVT-08, TC-EVENT-035.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    buyer = _create_user(db_session, email="buyer@example.com", role="user")
    event = _create_event(db_session)
    booking = _create_booking(
        db_session, user_id=buyer.id, event_id=event.id, status="cancelled"
    )

    response = client.delete(
        f"/api/events/{event.id}",
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_HAS_BOOKINGS"

    db_session.expire_all()
    assert db_session.get(Event, event.id) is not None
    assert db_session.get(Booking, booking.id) is not None


def test_delete_unknown_event_and_unauthorized_requests(
    db_session: Session,
) -> None:
    """Verify 404 for unknown event, 401 for guest, and 403 for regular user.

    Covers: FR-EVENT-006, FR-ADMIN-002, TC-EVENT-036.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    regular_user = _create_user(db_session, email="user@example.com", role="user")
    event = _create_event(db_session)

    not_found = client.delete(
        "/api/events/999999",
        headers=_auth_headers(admin, clock),
    )
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "EVENT_NOT_FOUND"

    unauth = client.delete(f"/api/events/{event.id}")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

    as_user = client.delete(
        f"/api/events/{event.id}",
        headers=_auth_headers(regular_user, clock),
    )
    assert as_user.status_code == 403
    assert as_user.json()["error"]["code"] == "FORBIDDEN"


def test_delete_event_non_integer_id_returns_422(db_session: Session) -> None:
    """Verify non-integer path parameter returns 422 VALIDATION_ERROR.

    Covers: FR-EVENT-006, TC-EVENT-037.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")

    response = client.delete(
        "/api/events/not-an-id",
        headers=_auth_headers(admin, clock),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
