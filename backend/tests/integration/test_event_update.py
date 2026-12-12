"""Integration tests for admin event updates (TC-EVENT-026..032)."""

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


def _create_event(
    db_session: Session,
    *,
    event_code: str = "TECH-101",
    starts_at: datetime = datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
    ticket_price: Decimal = Decimal("500.00"),
    capacity: int = 100,
    seats_available: int = 75,
) -> Event:
    """Insert an event directly into PostgreSQL (allowing past starts_at or custom seats)."""
    event = Event(
        event_code=event_code,
        name="Original Conference",
        venue="Original Venue",
        category="conference",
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


def _update_payload(**overrides: object) -> dict[str, object]:
    """Return a valid PUT /api/events/{id} request body with optional overrides."""
    payload: dict[str, object] = {
        "event_code": "TECH-202",
        "name": "Updated Conference",
        "venue": "New Convention Centre",
        "category": "sports",
        "starts_at": "2030-07-20T14:00:00Z",
        "ticket_price": "750.00",
    }
    payload.update(overrides)
    return payload


def test_admin_updates_event_returns_200_and_preserves_inventory(
    db_session: Session,
) -> None:
    """Verify admin PUT /api/events/{id} updates fields without altering capacity/seats.

    Covers: FR-EVENT-005, BR-EVT-09, TC-EVENT-026, SRS §16.4 #6.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    event = _create_event(db_session, capacity=100, seats_available=75)

    response = client.put(
        f"/api/events/{event.id}",
        json=_update_payload(),
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == event.id
    assert body["event_code"] == "TECH-202"
    assert body["name"] == "Updated Conference"
    assert body["venue"] == "New Convention Centre"
    assert body["category"] == "sports"
    assert datetime.fromisoformat(body["starts_at"]) == datetime(
        2030, 7, 20, 14, 0, 0, tzinfo=timezone.utc
    )
    assert Decimal(str(body["ticket_price"])) == Decimal("750.00")
    assert body["capacity"] == 100
    assert body["seats_available"] == 75

    db_session.expire_all()
    persisted = db_session.get(Event, event.id)
    assert persisted is not None
    assert persisted.event_code == "TECH-202"
    assert persisted.capacity == 100
    assert persisted.seats_available == 75


def test_update_event_to_other_code_returns_409_and_own_code_returns_200(
    db_session: Session,
) -> None:
    """Verify updating to another event's code returns 409, while own code succeeds.

    Covers: FR-EVENT-002, FR-EVENT-005, BR-EVT-01, TC-EVENT-027.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    headers = _auth_headers(admin, clock)
    first = _create_event(db_session, event_code="FIRST-1")
    second = _create_event(db_session, event_code="SECOND-2")

    conflict = client.put(
        f"/api/events/{second.id}",
        json=_update_payload(event_code=" first-1 "),
        headers=headers,
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "EVENT_CODE_EXISTS"

    own = client.put(
        f"/api/events/{second.id}",
        json=_update_payload(event_code="SECOND-2"),
        headers=headers,
    )
    assert own.status_code == 200
    assert own.json()["event_code"] == "SECOND-2"
    assert first.event_code == "FIRST-1"


def test_update_unknown_event_returns_404(db_session: Session) -> None:
    """Verify PUT /api/events/{id} for a nonexistent event returns 404 EVENT_NOT_FOUND.

    Covers: FR-EVENT-005, TC-EVENT-028, SRS §16.4 #6.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")

    response = client.put(
        "/api/events/999999",
        json=_update_payload(),
        headers=_auth_headers(admin, clock),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_update_event_rejects_capacity_and_seats_available_with_422(
    db_session: Session,
) -> None:
    """Verify PUT /api/events/{id} rejects capacity and seats_available with 422.

    Covers: FR-EVENT-005, BR-EVT-09, TC-EVENT-029.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    headers = _auth_headers(admin, clock)
    event = _create_event(db_session)

    with_capacity = client.put(
        f"/api/events/{event.id}",
        json=_update_payload(capacity=200),
        headers=headers,
    )
    assert with_capacity.status_code == 422
    assert with_capacity.json()["error"]["code"] == "VALIDATION_ERROR"

    with_seats = client.put(
        f"/api/events/{event.id}",
        json=_update_payload(seats_available=50),
        headers=headers,
    )
    assert with_seats.status_code == 422
    assert with_seats.json()["error"]["code"] == "VALIDATION_ERROR"


def test_update_started_event_returns_409_event_already_started(
    db_session: Session,
) -> None:
    """Verify updating an event whose starts_at <= now returns 409 EVENT_ALREADY_STARTED.

    Covers: FR-EVENT-005, BR-EVT-07, TC-EVENT-030.
    """
    clock = FixedClock(datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    started = _create_event(
        db_session,
        event_code="PAST-1",
        starts_at=datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    response = client.put(
        f"/api/events/{started.id}",
        json=_update_payload(event_code="PAST-1"),
        headers=_auth_headers(admin, clock),
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"


def test_update_event_price_does_not_alter_existing_bookings(
    db_session: Session,
) -> None:
    """Verify changing ticket_price leaves historical booking prices untouched.

    Covers: FR-EVENT-005, BR-BOOK-06, TC-EVENT-031.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")
    buyer = _create_user(db_session, email="buyer@example.com", role="user")
    event = _create_event(db_session, ticket_price=Decimal("500.00"))
    booking = Booking(
        user_id=buyer.id,
        event_id=event.id,
        tickets=2,
        ticket_price_at_booking=Decimal("500.00"),
        total_price=Decimal("1000.00"),
        status="confirmed",
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    response = client.put(
        f"/api/events/{event.id}",
        json=_update_payload(event_code=event.event_code, ticket_price="750.00"),
        headers=_auth_headers(admin, clock),
    )
    assert response.status_code == 200
    assert Decimal(str(response.json()["ticket_price"])) == Decimal("750.00")

    db_session.expire_all()
    persisted_booking = db_session.execute(
        select(Booking).where(Booking.id == booking.id)
    ).scalar_one()
    assert persisted_booking.ticket_price_at_booking == Decimal("500.00")
    assert persisted_booking.total_price == Decimal("1000.00")


def test_update_event_rejects_unauthenticated_and_regular_user(
    db_session: Session,
) -> None:
    """Verify unauthenticated PUT gets 401 and regular user gets 403 before validation.

    Covers: FR-ADMIN-002, TC-EVENT-032.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    regular_user = _create_user(db_session, email="user@example.com", role="user")
    event = _create_event(db_session)

    unauth = client.put(f"/api/events/{event.id}", json={"invalid": "body"})
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

    as_user = client.put(
        f"/api/events/{event.id}",
        json={"invalid": "body"},
        headers=_auth_headers(regular_user, clock),
    )
    assert as_user.status_code == 403
    assert as_user.json()["error"]["code"] == "FORBIDDEN"
