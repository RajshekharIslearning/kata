"""Integration tests for POST /api/auth/login (FR-AUTH-002, TC-AUTH-007..009)."""

from collections.abc import Generator
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.core.clock import FixedClock, get_clock
from app.core.config import Settings
from app.core.database import get_session
from app.main import create_app


@pytest.fixture()
def fixed_clock() -> FixedClock:
    """Provide a deterministic UTC clock for login token expiry checks."""
    return FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))


@pytest.fixture()
def client(
    db_session: Session, fixed_clock: FixedClock
) -> Generator[TestClient, None, None]:
    """Build a TestClient wired to the test DB session and FixedClock."""
    application = create_app()
    application.dependency_overrides[get_session] = lambda: db_session
    application.dependency_overrides[get_clock] = lambda: fixed_clock

    with TestClient(application) as test_client:
        yield test_client


def _register_alice(client: TestClient) -> dict[str, object]:
    resp = client.post(
        "/api/auth/register",
        json={
            "name": "Alice Example",
            "email": "alice@example.com",
            "password": "SecurePass123",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_login_valid_credentials_returns_200_and_jwt(
    client: TestClient, fixed_clock: FixedClock
) -> None:
    """Verify valid login returns 200, token metadata, public user, and valid JWT.

    Covers: FR-AUTH-002, TC-AUTH-007, SEC-02, SEC-03.
    """
    registered = _register_alice(client)

    response = client.post(
        "/api/auth/login",
        json={
            "email": "  Alice@Example.COM  ",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"access_token", "token_type", "expires_in", "user"}
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600

    user = body["user"]
    assert user == {
        "id": registered["id"],
        "name": "Alice Example",
        "email": "alice@example.com",
        "role": "user",
    }
    assert "password" not in user
    assert "password_hash" not in user

    from app.core.security import decode_access_token

    claims = decode_access_token(
        body["access_token"],
        secret=Settings().JWT_SECRET,
        now=fixed_clock.now(),
    )
    assert claims["sub"] == str(registered["id"])
    expected_exp = int((fixed_clock.now() + timedelta(minutes=60)).timestamp())
    assert claims["exp"] == expected_exp


def test_login_wrong_password_returns_401_invalid_credentials(
    client: TestClient,
) -> None:
    """Verify wrong password returns 401 with INVALID_CREDENTIALS error envelope.

    Covers: FR-AUTH-002, TC-AUTH-008, SEC-12.
    """
    _register_alice(client)

    response = client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "INVALID_CREDENTIALS"
    assert error["details"] == []
    assert error["request_id"]


def test_login_unknown_email_returns_identical_401_body_to_wrong_password(
    client: TestClient,
) -> None:
    """Verify unknown email and wrong password return identical 401 error bodies.

    Covers: FR-AUTH-002, TC-AUTH-009, SEC-12.
    """
    _register_alice(client)
    trace_header = {"X-Request-ID": "req-anti-enum-1"}

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword123"},
        headers=trace_header,
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword123"},
        headers=trace_header,
    )

    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert unknown_email.json() == wrong_pw.json()
