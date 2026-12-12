"""Integration tests for admin add-seats endpoint (TC-ADMIN-001..005)."""

from datetime import datetime, timezone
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


def _create_event(
    db_session: Session,
    *,
    event_code: str = "SEAT-101",
    starts_at: datetime = datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
    capacity: int = 100,
    seats_available: int = 40,
) -> Event:
    """Insert an event directly into PostgreSQL for add-seats tests."""
    event = Event(
        event_code=event_code,
        name="Seat Expansion Event",
        venue="Main Hall",
        category="conference",
        starts_at=starts_at,
        ticket_price=Decimal("250.00"),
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


def test_admin_adds_seats_increases_capacity_and_seats_available(
    db_session: Session,
) -> None:
    """Verify POST /api/events/{id}/add-seats raises both capacity and seats_available.

    Covers: FR-ADMIN-001, TC-ADMIN-001, SRS §16.4 #9.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    event = _create_event(db_session, capacity=100, seats_available=40)

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"seats": 50},
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == event.id
    assert body["capacity"] == 150
    assert body["seats_available"] == 90

    db_session.expire_all()
    persisted = db_session.get(Event, event.id)
    assert persisted is not None
    assert persisted.capacity == 150
    assert persisted.seats_available == 90


@pytest.mark.parametrize("bad_seats", [0, -1, 1.5, "5", True, 100_001])
def test_add_seats_rejects_invalid_seats_with_422(
    db_session: Session, bad_seats: object
) -> None:
    """Verify non-strict-int or out-of-range seats returns 422 VALIDATION_ERROR.

    Covers: FR-ADMIN-001, TC-ADMIN-002.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    event = _create_event(db_session)

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"seats": bad_seats},
        headers=_auth_headers(admin, clock),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_add_seats_unknown_event_non_admin_and_started_event(
    db_session: Session,
) -> None:
    """Verify 404 for unknown event, 401/403 for auth/role, and 409 for started event.

    Covers: FR-ADMIN-001, FR-ADMIN-002, BR-EVT-07, TC-ADMIN-003.
    """
    clock = FixedClock(datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    regular_user = _create_user(db_session, email="user@example.com", role="user")
    started = _create_event(
        db_session,
        event_code="STARTED-1",
        starts_at=datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    not_found = client.post(
        "/api/events/999999/add-seats",
        json={"seats": 10},
        headers=_auth_headers(admin, clock),
    )
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "EVENT_NOT_FOUND"

    unauth = client.post(
        f"/api/events/{started.id}/add-seats", json={"seats": "bad"}
    )
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

    as_user = client.post(
        f"/api/events/{started.id}/add-seats",
        json={"seats": "bad"},
        headers=_auth_headers(regular_user, clock),
    )
    assert as_user.status_code == 403
    assert as_user.json()["error"]["code"] == "FORBIDDEN"

    started_resp = client.post(
        f"/api/events/{started.id}/add-seats",
        json={"seats": 10},
        headers=_auth_headers(admin, clock),
    )
    assert started_resp.status_code == 409
    assert started_resp.json()["error"]["code"] == "EVENT_ALREADY_STARTED"


def test_add_seats_exceeding_capacity_limit_returns_409_and_boundary_succeeds(
    db_session: Session,
) -> None:
    """Verify exceeding 1,000,000 returns 409 CAPACITY_LIMIT_EXCEEDED without mutation.

    Covers: FR-ADMIN-001, INV-1, TC-ADMIN-004.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    headers = _auth_headers(admin, clock)
    event = _create_event(db_session, capacity=999_950, seats_available=500)

    exceeded = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"seats": 51},
        headers=headers,
    )
    assert exceeded.status_code == 409
    assert exceeded.json()["error"]["code"] == "CAPACITY_LIMIT_EXCEEDED"

    db_session.expire_all()
    unchanged = db_session.get(Event, event.id)
    assert unchanged is not None
    assert unchanged.capacity == 999_950
    assert unchanged.seats_available == 500

    at_limit = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"seats": 50},
        headers=headers,
    )
    assert at_limit.status_code == 200
    assert at_limit.json()["capacity"] == 1_000_000
    assert at_limit.json()["seats_available"] == 550


def test_add_seats_on_sold_out_event_preserves_inventory_invariant(
    db_session: Session,
) -> None:
    """Verify adding seats to a sold-out event preserves INV-2 with existing bookings.

    Covers: FR-ADMIN-001, INV-2, TC-ADMIN-005.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    buyer = _create_user(db_session, email="buyer@example.com", role="user")
    event = _create_event(db_session, capacity=10, seats_available=0)
    booking = Booking(
        user_id=buyer.id,
        event_id=event.id,
        tickets=10,
        ticket_price_at_booking=Decimal("250.00"),
        total_price=Decimal("2500.00"),
        status="confirmed",
    )
    db_session.add(booking)
    db_session.commit()

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"seats": 25},
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["capacity"] == 35
    assert body["seats_available"] == 25
    assert body["capacity"] == body["seats_available"] + booking.tickets
