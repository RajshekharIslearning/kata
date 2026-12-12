"""Integration tests for booking happy path and price snapshot (TC-BOOK-001..003, 012, 014, TC-ADMIN-005)."""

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
    db_session: Session, *, email: str = "user@example.com", role: str = "user"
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
    event_code: str = "BOOK-101",
    ticket_price: Decimal = Decimal("500.00"),
    capacity: int = 50,
    seats_available: int = 50,
    starts_at: datetime = datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
) -> Event:
    """Insert an event directly into PostgreSQL for booking tests."""
    event = Event(
        event_code=event_code,
        name="Bookable Concert",
        venue="City Arena",
        category="concert",
        starts_at=starts_at,
        ticket_price=ticket_price,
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


def test_user_books_valid_quantity_returns_201_and_reduces_seats(
    db_session: Session,
) -> None:
    """Verify POST /api/events/{id}/book creates a confirmed booking and reduces seats.

    Covers: FR-BOOK-001, FR-BOOK-004, BR-BOOK-05, TC-BOOK-001, TC-BOOK-012, SRS §16.2.
    """
    now = datetime(2030, 1, 1, 9, 30, 0, tzinfo=timezone.utc)
    clock = FixedClock(now)
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(db_session, capacity=20, seats_available=20)

    response = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 3},
        headers=_auth_headers(user, clock),
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body.keys()) == {
        "id",
        "tickets",
        "ticket_price_at_booking",
        "total_price",
        "status",
        "booked_at",
        "cancelled_at",
        "can_cancel",
        "event",
    }
    assert body["tickets"] == 3
    assert Decimal(str(body["ticket_price_at_booking"])) == Decimal("500.00")
    assert Decimal(str(body["total_price"])) == Decimal("1500.00")
    assert body["status"] == "confirmed"
    assert datetime.fromisoformat(body["booked_at"]) == now
    assert body["cancelled_at"] is None
    assert body["can_cancel"] is True
    assert set(body["event"].keys()) == {
        "id",
        "event_code",
        "name",
        "venue",
        "category",
        "starts_at",
    }
    assert body["event"]["id"] == event.id
    assert body["event"]["event_code"] == "BOOK-101"

    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event is not None
    assert persisted_event.seats_available == 17

    persisted_booking = db_session.get(Booking, body["id"])
    assert persisted_booking is not None
    assert persisted_booking.user_id == user.id
    assert persisted_booking.status == "confirmed"
    assert persisted_booking.booked_at == now


def test_booking_computes_exact_decimal_total(db_session: Session) -> None:
    """Verify 19.99 x 3 yields exact 59.97 total_price without floating-point drift.

    Covers: FR-BOOK-004, BR-BOOK-06, TC-BOOK-002.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    event = _create_event(db_session, ticket_price=Decimal("19.99"))

    response = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 3},
        headers=_auth_headers(user, clock),
    )

    assert response.status_code == 201
    body = response.json()
    assert str(body["ticket_price_at_booking"]) == "19.99"
    assert str(body["total_price"]) == "59.97"


def test_booking_snapshots_price_when_event_price_changes_later(
    db_session: Session,
) -> None:
    """Verify historical booking keeps original price while later booking uses new price.

    Covers: FR-BOOK-004, BR-BOOK-06, TC-BOOK-003.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    user = _create_user(db_session, email="user@example.com", role="user")
    event = _create_event(db_session, ticket_price=Decimal("100.00"))

    first = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 2},
        headers=_auth_headers(user, clock),
    )
    assert first.status_code == 201
    first_id = first.json()["id"]

    update_resp = client.put(
        f"/api/events/{event.id}",
        json={
            "event_code": event.event_code,
            "name": event.name,
            "venue": event.venue,
            "category": event.category,
            "starts_at": "2030-06-15T10:00:00Z",
            "ticket_price": "250.00",
        },
        headers=_auth_headers(admin, clock),
    )
    assert update_resp.status_code == 200

    second = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 1},
        headers=_auth_headers(user, clock),
    )
    assert second.status_code == 201
    assert str(second.json()["ticket_price_at_booking"]) == "250.00"
    assert str(second.json()["total_price"]) == "250.00"

    db_session.expire_all()
    first_row = db_session.get(Booking, first_id)
    assert first_row is not None
    assert first_row.ticket_price_at_booking == Decimal("100.00")
    assert first_row.total_price == Decimal("200.00")


def test_admin_can_book_and_newly_added_seats_are_bookable(
    db_session: Session,
) -> None:
    """Verify admins can book tickets and seats added via add-seats can be booked.

    Covers: FR-BOOK-001, FR-ADMIN-001, INV-2, TC-BOOK-014, TC-ADMIN-005.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    headers = _auth_headers(admin, clock)
    event = _create_event(db_session, capacity=10, seats_available=0)

    existing = Booking(
        user_id=admin.id,
        event_id=event.id,
        tickets=10,
        ticket_price_at_booking=Decimal("500.00"),
        total_price=Decimal("5000.00"),
        status="confirmed",
    )
    db_session.add(existing)
    db_session.commit()

    added = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"seats": 5},
        headers=headers,
    )
    assert added.status_code == 200

    booked = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 4},
        headers=headers,
    )
    assert booked.status_code == 201

    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event is not None
    confirmed_sum = db_session.execute(
        select(func.coalesce(func.sum(Booking.tickets), 0)).where(
            Booking.event_id == event.id, Booking.status == "confirmed"
        )
    ).scalar_one()
    assert persisted_event.capacity == 15
    assert persisted_event.seats_available == 1
    assert persisted_event.capacity == persisted_event.seats_available + confirmed_sum
