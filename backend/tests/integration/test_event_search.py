"""Integration tests for event search and filtering (TC-EVENT-016..025, TC-SEC-001)."""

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
    name: str,
    venue: str = "Main Hall",
    category: str = "conference",
    starts_at: datetime = datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
    ticket_price: Decimal = Decimal("500.00"),
) -> Event:
    """Insert an event directly into PostgreSQL for search tests."""
    event = Event(
        event_code=event_code,
        name=name,
        venue=venue,
        category=category,
        starts_at=starts_at,
        ticket_price=ticket_price,
        capacity=100,
        seats_available=100,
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


def test_search_by_name_venue_and_category_and_route_precedence(
    db_session: Session,
) -> None:
    """Verify /api/events/search filters by name, venue, category and is not 422.

    Covers: FR-EVENT-004, TC-EVENT-016, TC-EVENT-017, TC-EVENT-018, TC-EVENT-024.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    tech = _create_event(
        db_session,
        event_code="CONF-1",
        name="PyCon Tech Summit",
        venue="Convention Centre, Ahmedabad",
        category="conference",
    )
    sport = _create_event(
        db_session,
        event_code="SPORT-1",
        name="City Marathon",
        venue="Riverfront Stadium",
        category="sports",
    )

    unauth = client.get("/api/events/search")
    assert unauth.status_code == 401

    by_name = client.get("/api/events/search?name=tech", headers=headers)
    assert by_name.status_code == 200
    assert [i["id"] for i in by_name.json()["items"]] == [tech.id]

    by_venue = client.get("/api/events/search?venue=riverfront", headers=headers)
    assert by_venue.status_code == 200
    assert [i["id"] for i in by_venue.json()["items"]] == [sport.id]

    by_cat = client.get("/api/events/search?category=sports", headers=headers)
    assert by_cat.status_code == 200
    assert [i["id"] for i in by_cat.json()["items"]] == [sport.id]

    bad_cat = client.get("/api/events/search?category=unknown", headers=headers)
    assert bad_cat.status_code == 422
    assert bad_cat.json()["error"]["code"] == "VALIDATION_ERROR"


def test_search_date_range_and_price_range_inclusive_and_validation(
    db_session: Session,
) -> None:
    """Verify inclusive date/price bounds and 422 on naive or inverted ranges.

    Covers: FR-EVENT-004, TC-EVENT-019, TC-EVENT-020.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    e1 = _create_event(
        db_session,
        event_code="EVT-JAN",
        name="Jan Event",
        starts_at=datetime(2030, 1, 10, 10, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("100.00"),
    )
    e2 = _create_event(
        db_session,
        event_code="EVT-FEB",
        name="Feb Event",
        starts_at=datetime(2030, 2, 10, 10, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("300.00"),
    )

    date_match = client.get(
        "/api/events/search?date_from=2030-01-10T10:00:00Z&date_to=2030-01-10T10:00:00Z",
        headers=headers,
    )
    assert date_match.status_code == 200
    assert [i["id"] for i in date_match.json()["items"]] == [e1.id]

    price_match = client.get(
        "/api/events/search?min_price=200.00&max_price=300.00",
        headers=headers,
    )
    assert price_match.status_code == 200
    assert [i["id"] for i in price_match.json()["items"]] == [e2.id]

    naive_date = client.get(
        "/api/events/search?date_from=2030-01-10T10:00:00", headers=headers
    )
    assert naive_date.status_code == 422

    inverted_dates = client.get(
        "/api/events/search?date_from=2030-02-01T00:00:00Z&date_to=2030-01-01T00:00:00Z",
        headers=headers,
    )
    assert inverted_dates.status_code == 422

    inverted_prices = client.get(
        "/api/events/search?min_price=500&max_price=100", headers=headers
    )
    assert inverted_prices.status_code == 422

    neg_price = client.get("/api/events/search?min_price=-1", headers=headers)
    assert neg_price.status_code == 422


def test_search_combined_filters_no_match_and_excludes_past_events(
    db_session: Session,
) -> None:
    """Verify AND semantics, empty 200 result, and exclusion of past events.

    Covers: FR-EVENT-004, TC-EVENT-021, TC-EVENT-023, TC-EVENT-025.
    """
    clock = FixedClock(datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    _create_event(
        db_session,
        event_code="PAST-CONF",
        name="Past Tech Conf",
        venue="Hall A",
        category="conference",
        starts_at=datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("200.00"),
    )
    target = _create_event(
        db_session,
        event_code="FUT-CONF",
        name="Future Tech Conf",
        venue="Hall A",
        category="conference",
        starts_at=datetime(2030, 3, 1, 12, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("200.00"),
    )
    _create_event(
        db_session,
        event_code="FUT-OTHER",
        name="Future Tech Conf",
        venue="Hall B",
        category="conference",
        starts_at=datetime(2030, 3, 1, 12, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("200.00"),
    )

    combined = client.get(
        "/api/events/search?name=Tech&venue=Hall%20A&category=conference&min_price=100&max_price=250",
        headers=headers,
    )
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert [i["id"] for i in combined.json()["items"]] == [target.id]

    no_match = client.get("/api/events/search?name=Nonexistent", headers=headers)
    assert no_match.status_code == 200
    assert no_match.json()["items"] == []
    assert no_match.json()["total"] == 0


def test_search_escapes_ilike_wildcards_and_treats_sqli_as_data(
    db_session: Session,
) -> None:
    """Verify %, _, and \\ match literally in ILIKE and SQLi strings are safe.

    Covers: FR-EVENT-004, TC-EVENT-022, TC-SEC-001.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    user = _create_user(db_session)
    headers = _auth_headers(user, clock)

    literal_pct = _create_event(
        db_session, event_code="PCT-1", name="50% Off Gala", venue="Arena_1"
    )
    _create_event(
        db_session, event_code="PLAIN-1", name="500 Off Gala", venue="ArenaX1"
    )

    pct_resp = client.get("/api/events/search?name=50%25", headers=headers)
    assert pct_resp.status_code == 200
    assert [i["id"] for i in pct_resp.json()["items"]] == [literal_pct.id]

    underscore_resp = client.get(
        "/api/events/search?venue=Arena_", headers=headers
    )
    assert underscore_resp.status_code == 200
    assert [i["id"] for i in underscore_resp.json()["items"]] == [literal_pct.id]

    sqli_resp = client.get(
        "/api/events/search",
        params={"name": "'; DROP TABLE events; --"},
        headers=headers,
    )
    assert sqli_resp.status_code == 200
    assert sqli_resp.json()["items"] == []
    assert db_session.execute(select(func.count(Event.id))).scalar_one() == 2
