"""Integration tests for admin event creation (TC-EVENT-001, TC-EVENT-002, TC-EVENT-011)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
    db_session: Session, *, email: str, role: str
) -> User:
    """Insert a user or admin directly into PostgreSQL for auth setup."""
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


def _auth_headers(user: User, clock: FixedClock) -> dict[str, str]:
    """Mint a Bearer token header for the given user using the injected clock."""
    token = create_access_token(
        subject=str(user.id),
        secret=Settings().JWT_SECRET,
        now=clock.now(),
        expires_minutes=60,
    )
    return {"Authorization": f"Bearer {token}"}


def _valid_event_payload(**overrides: object) -> dict[str, object]:
    """Return a valid POST /api/events request body with optional overrides."""
    payload: dict[str, object] = {
        "event_code": "TECH-101",
        "name": "Technology Conference",
        "venue": "Ahmedabad Convention Centre",
        "category": "conference",
        "starts_at": "2030-06-15T10:00:00Z",
        "ticket_price": "500.00",
        "capacity": 100,
    }
    payload.update(overrides)
    return payload


def test_admin_creates_event_returns_201_and_persists(db_session: Session) -> None:
    """Verify an admin can create an event and seats_available starts equal to capacity.

    Covers: FR-EVENT-001, FR-EVENT-007, FR-ADMIN-002, TC-EVENT-001, SRS §16.4 #3.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")

    response = client.post(
        "/api/events",
        json=_valid_event_payload(),
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body.keys()) == {
        "id",
        "event_code",
        "name",
        "venue",
        "category",
        "starts_at",
        "ticket_price",
        "capacity",
        "seats_available",
    }
    assert isinstance(body["id"], int)
    assert body["event_code"] == "TECH-101"
    assert body["name"] == "Technology Conference"
    assert body["venue"] == "Ahmedabad Convention Centre"
    assert body["category"] == "conference"
    assert datetime.fromisoformat(body["starts_at"]) == datetime(
        2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc
    )
    assert Decimal(str(body["ticket_price"])) == Decimal("500.00")
    assert body["capacity"] == 100
    assert body["seats_available"] == body["capacity"]
    assert "password" not in response.text
    assert "password_hash" not in response.text

    persisted = db_session.execute(
        select(Event).where(Event.id == body["id"])
    ).scalar_one_or_none()
    assert persisted is not None
    assert persisted.event_code == "TECH-101"
    assert persisted.capacity == 100
    assert persisted.seats_available == 100
    assert persisted.ticket_price == Decimal("500.00")


def test_create_event_trims_and_uppercases_event_code(db_session: Session) -> None:
    """Verify event_code is trimmed and normalized to uppercase before storage.

    Covers: FR-EVENT-001, FR-EVENT-007, TC-EVENT-002, BR-EVT-02.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_user(db_session, email="admin@example.com", role="admin")

    response = client.post(
        "/api/events",
        json=_valid_event_payload(event_code=" tech-1 "),
        headers=_auth_headers(admin, clock),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["event_code"] == "TECH-1"

    persisted = db_session.execute(
        select(Event).where(Event.id == body["id"])
    ).scalar_one_or_none()
    assert persisted is not None
    assert persisted.event_code == "TECH-1"


def test_create_event_rejects_unauthenticated_and_regular_user(
    db_session: Session,
) -> None:
    """Verify unauthenticated requests get 401 and regular users get 403 FORBIDDEN.

    Covers: FR-ADMIN-002, TC-EVENT-011, SRS §16.4 #3.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    regular_user = _create_user(db_session, email="user@example.com", role="user")

    unauth_response = client.post("/api/events", json=_valid_event_payload())
    assert unauth_response.status_code == 401
    assert unauth_response.headers.get("WWW-Authenticate") == "Bearer"
    unauth_body = unauth_response.json()
    assert set(unauth_body.keys()) == {"error"}
    assert unauth_body["error"]["code"] == "UNAUTHENTICATED"

    user_response = client.post(
        "/api/events",
        json=_valid_event_payload(),
        headers=_auth_headers(regular_user, clock),
    )
    assert user_response.status_code == 403
    user_body = user_response.json()
    assert set(user_body.keys()) == {"error"}
    assert user_body["error"]["code"] == "FORBIDDEN"

    event_count = db_session.execute(select(func.count(Event.id))).scalar_one()
    assert event_count == 0
