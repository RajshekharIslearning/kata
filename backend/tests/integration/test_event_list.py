"""Integration tests for listing upcoming events (TC-EVENT-012..015)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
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
    event_code: str,
    starts_at: datetime,
    capacity: int = 50,
    seats_available: int = 50,
) -> Event:
    """Insert an event directly into PostgreSQL (allowing past or sold-out events)."""
    event = Event(
        event_code=event_code,
        name=f"Event {event_code}",
        venue="Test Venue",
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


def test_list_events_returns_only_upcoming_ordered_by_starts_at_then_id(
    db_session: Session,
) -> None:
    """Verify GET /api/events returns only upcoming events sorted starts_at ASC, id ASC.

    Covers: FR-EVENT-003, BR-EVT-10, TC-EVENT-012, SRS §16.4 #4.
    """
    clock = FixedClock(datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)

    _create_event(
        db_session,
        event_code="PAST-1",
        starts_at=datetime(2030, 1, 1, 11, 59, 59, tzinfo=timezone.utc),
    )
    later = _create_event(
        db_session,
        event_code="LATER-1",
        starts_at=datetime(2030, 1, 3, 10, 0, 0, tzinfo=timezone.utc),
    )
    same_time_first = _create_event(
        db_session,
        event_code="SOON-A",
        starts_at=datetime(2030, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
    )
    same_time_second = _create_event(
        db_session,
        event_code="SOON-B",
        starts_at=datetime(2030, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
    )

    unauth = client.get("/api/events")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

    response = client.get("/api/events", headers=_auth_headers(user, clock))
    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"items", "page", "page_size", "total"}
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [
        same_time_first.id,
        same_time_second.id,
        later.id,
    ]


def test_list_events_excludes_event_starting_at_exact_now(
    db_session: Session,
) -> None:
    """Verify an event with starts_at == clock.now() is excluded from upcoming events.

    Covers: FR-EVENT-003, BR-EVT-10, TC-EVENT-013.
    """
    now = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FixedClock(now)
    client = _make_client(db_session, clock)
    user = _create_user(db_session)

    _create_event(db_session, event_code="EXACT-NOW", starts_at=now)
    upcoming = _create_event(
        db_session,
        event_code="ONE-SEC-LATER",
        starts_at=datetime(2030, 1, 1, 12, 0, 1, tzinfo=timezone.utc),
    )

    response = client.get("/api/events", headers=_auth_headers(user, clock))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [upcoming.id]


def test_list_events_pagination_defaults_slicing_and_validation(
    db_session: Session,
) -> None:
    """Verify pagination slicing and 422 rejection of invalid page/page_size values.

    Covers: FR-EVENT-003, TC-EVENT-014, SRS §16.1.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    e1 = _create_event(
        db_session,
        event_code="EVT-001",
        starts_at=datetime(2030, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
    )
    e2 = _create_event(
        db_session,
        event_code="EVT-002",
        starts_at=datetime(2030, 1, 3, 10, 0, 0, tzinfo=timezone.utc),
    )
    e3 = _create_event(
        db_session,
        event_code="EVT-003",
        starts_at=datetime(2030, 1, 4, 10, 0, 0, tzinfo=timezone.utc),
    )

    page2 = client.get("/api/events?page=2&page_size=2", headers=headers)
    assert page2.status_code == 200
    body = page2.json()
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [e3.id]
    assert e1.id != e2.id

    bad_page = client.get("/api/events?page=0", headers=headers)
    assert bad_page.status_code == 422
    assert bad_page.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_size_high = client.get("/api/events?page_size=101", headers=headers)
    assert bad_size_high.status_code == 422
    assert bad_size_high.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_size_low = client.get("/api/events?page_size=0", headers=headers)
    assert bad_size_low.status_code == 422
    assert bad_size_low.json()["error"]["code"] == "VALIDATION_ERROR"


def test_list_events_includes_sold_out_upcoming_event(db_session: Session) -> None:
    """Verify sold-out upcoming events appear in the list with seats_available == 0.

    Covers: FR-EVENT-003, TC-EVENT-015.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)

    sold_out = _create_event(
        db_session,
        event_code="SOLD-OUT-1",
        starts_at=datetime(2030, 2, 1, 10, 0, 0, tzinfo=timezone.utc),
        capacity=50,
        seats_available=0,
    )

    response = client.get("/api/events", headers=_auth_headers(user, clock))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == sold_out.id
    assert body["items"][0]["seats_available"] == 0
