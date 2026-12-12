"""Integration tests for GET /api/bookings/me (TC-BOOK-015..019)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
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


def _create_user(db_session: Session, *, email: str) -> User:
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
    event_code: str,
    starts_at: datetime,
) -> Event:
    """Insert an event directly into PostgreSQL."""
    event = Event(
        event_code=event_code,
        name=f"Event {event_code}",
        venue="Main Venue",
        category="conference",
        starts_at=starts_at,
        ticket_price=Decimal("200.00"),
        capacity=50,
        seats_available=45,
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def _create_booking(
    db_session: Session,
    *,
    user_id: int,
    event_id: int,
    booked_at: datetime,
    status: str = "confirmed",
) -> Booking:
    """Insert a booking directly into PostgreSQL."""
    cancelled_at = booked_at if status == "cancelled" else None
    booking = Booking(
        user_id=user_id,
        event_id=event_id,
        tickets=2,
        ticket_price_at_booking=Decimal("200.00"),
        total_price=Decimal("400.00"),
        status=status,
        booked_at=booked_at,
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


def test_my_bookings_returns_only_callers_sorted_newest_first(
    db_session: Session,
) -> None:
    """Verify GET /api/bookings/me scopes by token user and sorts booked_at DESC, id DESC.

    Covers: FR-BOOK-005, TC-BOOK-015.
    """
    clock = FixedClock(datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    alice = _create_user(db_session, email="alice@example.com")
    bob = _create_user(db_session, email="bob@example.com")
    event = _create_event(
        db_session,
        event_code="MY-101",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
    )

    oldest = _create_booking(
        db_session,
        user_id=alice.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 8, 0, 0, tzinfo=timezone.utc),
    )
    same_ts_first = _create_booking(
        db_session,
        user_id=alice.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
    )
    same_ts_second = _create_booking(
        db_session,
        user_id=alice.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
    )
    _create_booking(
        db_session,
        user_id=bob.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
    )

    response = client.get(
        f"/api/bookings/me?user_id={bob.id}",
        headers=_auth_headers(alice, clock),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [
        same_ts_second.id,
        same_ts_first.id,
        oldest.id,
    ]


def test_my_bookings_empty_and_unauthenticated(db_session: Session) -> None:
    """Verify empty bookings returns 200 empty envelope and unauthenticated gets 401.

    Covers: FR-BOOK-005, TC-BOOK-016, TC-BOOK-018.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session, email="empty@example.com")

    unauth = client.get("/api/bookings/me")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

    response = client.get("/api/bookings/me", headers=_auth_headers(user, clock))
    assert response.status_code == 200
    assert response.json() == {"items": [], "page": 1, "page_size": 20, "total": 0}


def test_my_bookings_includes_cancelled_and_computes_can_cancel(
    db_session: Session,
) -> None:
    """Verify cancelled bookings are included and can_cancel reflects status and clock.

    Covers: FR-BOOK-005, TC-BOOK-017, SRS §16.2.
    """
    now = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FixedClock(now)
    client = _make_client(db_session, clock)
    user = _create_user(db_session, email="flags@example.com")

    upcoming = _create_event(
        db_session,
        event_code="UP-1",
        starts_at=datetime(2030, 1, 2, 12, 0, 0, tzinfo=timezone.utc),
    )
    started = _create_event(
        db_session,
        event_code="ST-1",
        starts_at=now,
    )

    b_cancellable = _create_booking(
        db_session,
        user_id=user.id,
        event_id=upcoming.id,
        booked_at=datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
        status="confirmed",
    )
    b_cancelled = _create_booking(
        db_session,
        user_id=user.id,
        event_id=upcoming.id,
        booked_at=datetime(2030, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
        status="cancelled",
    )
    b_started = _create_booking(
        db_session,
        user_id=user.id,
        event_id=started.id,
        booked_at=datetime(2030, 1, 1, 11, 30, 0, tzinfo=timezone.utc),
        status="confirmed",
    )

    response = client.get("/api/bookings/me", headers=_auth_headers(user, clock))
    assert response.status_code == 200
    by_id = {item["id"]: item for item in response.json()["items"]}
    assert by_id[b_cancellable.id]["can_cancel"] is True
    assert by_id[b_cancelled.id]["status"] == "cancelled"
    assert by_id[b_cancelled.id]["can_cancel"] is False
    assert by_id[b_started.id]["can_cancel"] is False


def test_my_bookings_pagination_and_bounds_validation(db_session: Session) -> None:
    """Verify pagination slicing and 422 on invalid page/page_size parameters.

    Covers: FR-BOOK-005, TC-BOOK-019, SRS §16.1.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session, email="page@example.com")
    headers = _auth_headers(user, clock)
    event = _create_event(
        db_session,
        event_code="PG-1",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
    )

    b1 = _create_booking(
        db_session,
        user_id=user.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 1, 0, 0, tzinfo=timezone.utc),
    )
    _create_booking(
        db_session,
        user_id=user.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 2, 0, 0, tzinfo=timezone.utc),
    )
    _create_booking(
        db_session,
        user_id=user.id,
        event_id=event.id,
        booked_at=datetime(2030, 1, 1, 3, 0, 0, tzinfo=timezone.utc),
    )

    page2 = client.get("/api/bookings/me?page=2&page_size=2", headers=headers)
    assert page2.status_code == 200
    body = page2.json()
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [b1.id]

    assert client.get("/api/bookings/me?page=0", headers=headers).status_code == 422
    assert (
        client.get("/api/bookings/me?page_size=101", headers=headers).status_code == 422
    )
    assert (
        client.get("/api/bookings/me?page_size=0", headers=headers).status_code == 422
    )
