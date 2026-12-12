"""Integration tests for POST /api/auth/register (FR-AUTH-001, TC-AUTH-001..006, 020)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import create_app
from app.users.models import User


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Build a TestClient wired to the test DB session when get_session exists."""
    application = create_app()
    try:
        from app.core.database import get_session
    except ImportError:
        get_session = None

    if get_session is not None:
        application.dependency_overrides[get_session] = lambda: db_session

    with TestClient(application) as test_client:
        yield test_client


def test_register_valid_user_returns_201_and_public_fields(
    client: TestClient,
) -> None:
    """Verify valid registration returns 201 with public fields and role 'user'.

    Covers: FR-AUTH-001, TC-AUTH-001, TC-SEC-006.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Alice Example",
            "email": "alice@example.com",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert set(data.keys()) == {"id", "name", "email", "role", "created_at"}
    assert isinstance(data["id"], int)
    assert data["name"] == "Alice Example"
    assert data["email"] == "alice@example.com"
    assert data["role"] == "user"
    assert "password" not in data
    assert "password_hash" not in data


def test_register_normalizes_email_and_persists_argon2id_hash(
    client: TestClient, db_session: Session
) -> None:
    """Verify email is trimmed/lowercased and password is stored as Argon2id hash.

    Covers: FR-AUTH-001, TC-AUTH-002, SEC-01.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": "  Alice Example  ",
            "email": "  Alice@Example.COM  ",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 201
    user = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert user is not None
    assert user.name == "Alice Example"
    assert user.role == "user"
    assert user.password_hash != "SecurePass123"
    assert user.password_hash.startswith("$argon2id$")


def test_register_duplicate_email_case_insensitive_returns_409(
    client: TestClient, db_session: Session
) -> None:
    """Verify duplicate email (any case) returns 409 EMAIL_ALREADY_REGISTERED.

    Covers: FR-AUTH-001, TC-AUTH-003, SRS §18.1.
    """
    first = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "password": "SecurePass123",
        },
    )
    assert first.status_code == 201

    second = client.post(
        "/api/auth/register",
        json={
            "name": "Alice Two",
            "email": "ALICE@example.com",
            "password": "AnotherPass123",
        },
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    count = db_session.scalar(select(func.count()).select_from(User))
    assert count == 1


def test_register_rejects_role_field_with_422(
    client: TestClient, db_session: Session
) -> None:
    """Verify supplying role='admin' in register body is rejected with 422.

    Covers: FR-AUTH-001, TC-AUTH-006, SEC-08.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Mallory",
            "email": "mallory@example.com",
            "password": "SecurePass123",
            "role": "admin",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize(
    "bad_email", ["not-an-email", "missing-domain@", "@example.com"]
)
def test_register_rejects_invalid_email_with_422(
    client: TestClient, bad_email: str
) -> None:
    """Verify invalid email formats are rejected with 422 VALIDATION_ERROR.

    Covers: FR-AUTH-001, TC-AUTH-004.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": bad_email,
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("bad_password", ["short77", "p" * 129])
def test_register_rejects_invalid_password_length_with_422(
    client: TestClient, bad_password: str
) -> None:
    """Verify passwords outside 8..128 characters are rejected with 422.

    Covers: FR-AUTH-001, TC-AUTH-005, SEC-01.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "password": bad_password,
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("bad_name", ["", "   ", "n" * 101])
def test_register_rejects_invalid_name_with_422(
    client: TestClient, bad_name: str
) -> None:
    """Verify blank or >100 char names are rejected with 422 VALIDATION_ERROR.

    Covers: FR-AUTH-001, TC-AUTH-020.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": bad_name,
            "email": "alice@example.com",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_register_rejects_unknown_fields_with_422(client: TestClient) -> None:
    """Verify unknown request fields are rejected with 422 VALIDATION_ERROR.

    Covers: FR-AUTH-001, SEC-06.
    """
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "password": "SecurePass123",
            "nickname": "ali",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
