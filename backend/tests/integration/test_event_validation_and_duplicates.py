"""Integration tests for event creation validation and duplicate codes (TC-EVENT-003..010)."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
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
    return TestClient(application, raise_server_exceptions=False)


def _create_admin(db_session: Session, *, email: str = "admin@example.com") -> User:
    """Insert an admin user directly into PostgreSQL for auth setup."""
    admin = User(
        name="Admin User",
        email=email,
        password_hash=hash_password("SecurePass123"),
        role="admin",
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


def _auth_headers(user: User, clock: FixedClock) -> dict[str, str]:
    """Mint a Bearer token header for the given user using the injected clock."""
    token = create_access_token(
        subject=str(user.id),
        secret=Settings().JWT_SECRET,
        now=clock.now(),
        expires_minutes=60,
    )
    return {"Authorization": f"Bearer {token}"}


def _valid_payload(**overrides: object) -> dict[str, object]:
    """Return a valid POST /api/events request payload with optional overrides."""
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


def _assert_validation_error(response: object, expected_field: str | None = None) -> None:
    """Assert HTTP 422 with the standard VALIDATION_ERROR envelope."""
    assert response.status_code == 422
    body = response.json()
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(body["error"]["details"], list) and body["error"]["details"]
    if expected_field is not None:
        fields = [d["field"] for d in body["error"]["details"]]
        assert expected_field in fields


def test_duplicate_event_code_returns_409_and_keeps_single_row(
    db_session: Session,
) -> None:
    """Verify duplicate event_code returns 409 EVENT_CODE_EXISTS and creates no second row.

    Covers: FR-EVENT-002, BR-EVT-01, TC-EVENT-003.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)
    headers = _auth_headers(admin, clock)

    first = client.post("/api/events", json=_valid_payload(), headers=headers)
    assert first.status_code == 201

    duplicate = client.post("/api/events", json=_valid_payload(), headers=headers)
    assert duplicate.status_code == 409
    body = duplicate.json()
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "EVENT_CODE_EXISTS"
    assert "TECH-101" in body["error"]["message"]

    count = db_session.execute(select(func.count(Event.id))).scalar_one()
    assert count == 1


def test_duplicate_event_code_differing_by_case_and_whitespace_returns_409(
    db_session: Session,
) -> None:
    """Verify event_code uniqueness is enforced after trim and uppercase normalization.

    Covers: FR-EVENT-002, BR-EVT-01, BR-EVT-02, TC-EVENT-004.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)
    headers = _auth_headers(admin, clock)

    first = client.post(
        "/api/events", json=_valid_payload(event_code="TECH-101"), headers=headers
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/events", json=_valid_payload(event_code=" tech-101 "), headers=headers
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "EVENT_CODE_EXISTS"

    count = db_session.execute(select(func.count(Event.id))).scalar_one()
    assert count == 1


@pytest.mark.parametrize(
    "bad_code",
    ["", "AB", "-TECH", "_TECH", "TECH 101", "TECH@101", "A" * 31],
)
def test_invalid_event_code_format_returns_422(
    db_session: Session, bad_code: str
) -> None:
    """Verify event_code values violating the pattern return 422 VALIDATION_ERROR.

    Covers: FR-EVENT-007, BR-EVT-02, TC-EVENT-005.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    response = client.post(
        "/api/events",
        json=_valid_payload(event_code=bad_code),
        headers=_auth_headers(admin, clock),
    )
    _assert_validation_error(response, "event_code")


@pytest.mark.parametrize(
    "missing_field",
    [
        "event_code",
        "name",
        "venue",
        "category",
        "starts_at",
        "ticket_price",
        "capacity",
    ],
)
def test_missing_required_field_returns_422_with_field_details(
    db_session: Session, missing_field: str
) -> None:
    """Verify omitting any required field returns 422 with per-field details.

    Covers: FR-EVENT-007, BR-EVT-03, TC-EVENT-006.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    payload = _valid_payload()
    payload.pop(missing_field)

    response = client.post(
        "/api/events", json=payload, headers=_auth_headers(admin, clock)
    )
    _assert_validation_error(response, missing_field)


def test_blank_name_and_venue_and_unknown_fields_return_422(
    db_session: Session,
) -> None:
    """Verify blank trimmed text fields, unknown fields, and seats_available return 422.

    Covers: FR-EVENT-001, FR-EVENT-007, BR-EVT-03, TC-EVENT-006.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)
    headers = _auth_headers(admin, clock)

    blank_name = client.post(
        "/api/events", json=_valid_payload(name="   "), headers=headers
    )
    _assert_validation_error(blank_name, "name")

    blank_venue = client.post(
        "/api/events", json=_valid_payload(venue="   "), headers=headers
    )
    _assert_validation_error(blank_venue, "venue")

    unknown = client.post(
        "/api/events", json=_valid_payload(extra_field="nope"), headers=headers
    )
    _assert_validation_error(unknown, "extra_field")

    seats_supplied = client.post(
        "/api/events", json=_valid_payload(seats_available=50), headers=headers
    )
    _assert_validation_error(seats_supplied, "seats_available")
    seats_messages = [
        d["message"]
        for d in seats_supplied.json()["error"]["details"]
        if d["field"] == "seats_available"
    ]
    assert any("capacity" in msg.lower() for msg in seats_messages)


def test_unknown_category_returns_422(db_session: Session) -> None:
    """Verify an unsupported event category returns 422 VALIDATION_ERROR.

    Covers: FR-EVENT-007, BR-EVT-04, TC-EVENT-007.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    response = client.post(
        "/api/events",
        json=_valid_payload(category="festival"),
        headers=_auth_headers(admin, clock),
    )
    _assert_validation_error(response, "category")


@pytest.mark.parametrize(
    "bad_price",
    ["-0.01", "-100", "10.123", 10.999, "1000000.01"],
)
def test_invalid_ticket_price_returns_422(
    db_session: Session, bad_price: object
) -> None:
    """Verify negative, >2 decimal place, or over-max ticket_price returns 422.

    Covers: FR-EVENT-007, BR-EVT-05, TC-EVENT-008.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    response = client.post(
        "/api/events",
        json=_valid_payload(ticket_price=bad_price),
        headers=_auth_headers(admin, clock),
    )
    _assert_validation_error(response, "ticket_price")


def test_zero_ticket_price_is_allowed(db_session: Session) -> None:
    """Verify ticket_price of 0.00 is accepted and returns 201.

    Covers: FR-EVENT-007, BR-EVT-05, TC-EVENT-008.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    response = client.post(
        "/api/events",
        json=_valid_payload(ticket_price="0.00"),
        headers=_auth_headers(admin, clock),
    )
    assert response.status_code == 201
    assert Decimal(str(response.json()["ticket_price"])) == Decimal("0.00")


@pytest.mark.parametrize(
    "bad_capacity",
    [0, -1, 1.5, "10", True, 1_000_001],
)
def test_invalid_capacity_returns_422(
    db_session: Session, bad_capacity: object
) -> None:
    """Verify non-strict-int, zero, negative, or out-of-range capacity returns 422.

    Covers: FR-EVENT-007, BR-EVT-05, TC-EVENT-009.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    response = client.post(
        "/api/events",
        json=_valid_payload(capacity=bad_capacity),
        headers=_auth_headers(admin, clock),
    )
    _assert_validation_error(response, "capacity")


@pytest.mark.parametrize(
    "bad_starts_at",
    [
        "2030-06-15T10:00:00",
        "2029-12-31T23:59:59Z",
        "2030-01-01T00:00:00Z",
    ],
)
def test_naive_or_non_future_starts_at_returns_422(
    db_session: Session, bad_starts_at: str
) -> None:
    """Verify naive, past, or equal-to-now starts_at values return 422.

    Covers: FR-EVENT-007, BR-EVT-06, TC-EVENT-010.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock)
    admin = _create_admin(db_session)

    response = client.post(
        "/api/events",
        json=_valid_payload(starts_at=bad_starts_at),
        headers=_auth_headers(admin, clock),
    )
    _assert_validation_error(response, "starts_at")
