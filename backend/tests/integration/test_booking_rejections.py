"""Integration tests for booking rejections and transaction rollback (TC-BOOK-004..011, 013)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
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
    """Insert a regular user directly into PostgreSQL for auth setup."""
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
    event_code: str = "REJ-101",
    capacity: int = 10,
    seats_available: int = 10,
    starts_at: datetime = datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
) -> Event:
    """Insert an event directly into PostgreSQL for booking rejection tests."""
    event = Event(
        event_code=event_code,
        name="Rejection Test Event",
        venue="Main Hall",
        category="conference",
        starts_at=starts_at,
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


@pytest.mark.parametrize(
    "payload",
    [
        {"tickets": 0},
        {"tickets": -1},
        {"tickets": 1.5},
        {"tickets": "2"},
        {"tickets": True},
        {"tickets": None},
        {},
    ],
)
def test_booking_rejects_invalid_ticket_quantities_with_422(
    db_session: Session, payload: dict[str, object]
) -> None:
    """Verify non-strict-int, <= 0, null, or missing tickets return 422 without changes.

    Covers: FR-BOOK-002, BR-BOOK-01, BR-BOOK-03, TC-BOOK-004.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(db_session, capacity=10, seats_available=10)

    response = client.post(
        f"/api/events/{event.id}/book",
        json=payload,
        headers=_auth_headers(user, clock),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    db_session.expire_all()
    assert db_session.get(Event, event.id).seats_available == 10
    assert db_session.execute(select(func.count(Booking.id))).scalar_one() == 0


def test_booking_exceeding_available_or_sold_out_returns_409_insufficient_seats(
    db_session: Session,
) -> None:
    """Verify tickets > seats_available and sold-out events return 409 INSUFFICIENT_SEATS.

    Covers: FR-BOOK-002, BR-BOOK-02, BR-BOOK-03, TC-BOOK-005, TC-BOOK-007.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    few_seats = _create_event(
        db_session, event_code="FEW-1", capacity=10, seats_available=3
    )
    sold_out = _create_event(
        db_session, event_code="ZERO-1", capacity=10, seats_available=0
    )

    too_many = client.post(
        f"/api/events/{few_seats.id}/book", json={"tickets": 4}, headers=headers
    )
    assert too_many.status_code == 409
    assert too_many.json()["error"]["code"] == "INSUFFICIENT_SEATS"

    zero_resp = client.post(
        f"/api/events/{sold_out.id}/book", json={"tickets": 1}, headers=headers
    )
    assert zero_resp.status_code == 409
    assert zero_resp.json()["error"]["code"] == "INSUFFICIENT_SEATS"

    db_session.expire_all()
    assert db_session.get(Event, few_seats.id).seats_available == 3
    assert db_session.get(Event, sold_out.id).seats_available == 0
    assert db_session.execute(select(func.count(Booking.id))).scalar_one() == 0


def test_booking_exact_remaining_seats_succeeds_leaving_zero(
    db_session: Session,
) -> None:
    """Verify booking tickets == seats_available returns 201 and leaves 0 seats.

    Covers: FR-BOOK-001, TC-BOOK-006.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(db_session, capacity=5, seats_available=5)

    response = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 5},
        headers=_auth_headers(user, clock),
    )
    assert response.status_code == 201

    db_session.expire_all()
    assert db_session.get(Event, event.id).seats_available == 0


def test_booking_started_or_exact_now_event_returns_409_precedence(
    db_session: Session,
) -> None:
    """Verify started or starts_at == now events return 409 EVENT_ALREADY_STARTED.

    Covers: FR-BOOK-003, BR-BOOK-04, TC-BOOK-008, TC-BOOK-009.
    """
    now = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FixedClock(now)
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    past_sold_out = _create_event(
        db_session,
        event_code="PAST-ZERO",
        capacity=10,
        seats_available=0,
        starts_at=datetime(2030, 1, 1, 11, 59, 59, tzinfo=timezone.utc),
    )
    exact_now = _create_event(
        db_session,
        event_code="EXACT-NOW",
        capacity=10,
        seats_available=10,
        starts_at=now,
    )

    past_resp = client.post(
        f"/api/events/{past_sold_out.id}/book", json={"tickets": 1}, headers=headers
    )
    assert past_resp.status_code == 409
    assert past_resp.json()["error"]["code"] == "EVENT_ALREADY_STARTED"

    now_resp = client.post(
        f"/api/events/{exact_now.id}/book", json={"tickets": 1}, headers=headers
    )
    assert now_resp.status_code == 409
    assert now_resp.json()["error"]["code"] == "EVENT_ALREADY_STARTED"


def test_booking_unknown_event_and_unauthenticated_return_404_and_401(
    db_session: Session,
) -> None:
    """Verify unknown event returns 404 EVENT_NOT_FOUND and guest gets 401.

    Covers: FR-BOOK-001, TC-BOOK-010, TC-BOOK-011.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(db_session)

    unknown = client.post(
        "/api/events/999999/book",
        json={"tickets": 1},
        headers=_auth_headers(user, clock),
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "EVENT_NOT_FOUND"

    unauth = client.post(f"/api/events/{event.id}/book", json={"tickets": "bad"})
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"


def test_booking_failure_after_seat_reservation_rolls_back_seats(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify an error during booking insert rolls back the reserved seats atomically.

    Covers: NFR-REL-01, BR-BOOK-08, TC-BOOK-013.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock, raise_server_exceptions=False)
    user = _create_user(db_session)
    event = _create_event(db_session, capacity=10, seats_available=10)

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Simulated DB failure after seat reservation")

    monkeypatch.setattr("app.bookings.service.insert_booking", _boom)

    response = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 4},
        headers=_auth_headers(user, clock),
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"

    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event is not None
    assert persisted_event.seats_available == 10
    assert db_session.execute(select(func.count(Booking.id))).scalar_one() == 0
