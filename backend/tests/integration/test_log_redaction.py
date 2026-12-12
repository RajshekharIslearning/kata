"""Integration tests verifying passwords and JWTs never appear in logs (TC-SEC-007)."""

from datetime import datetime, timezone
import logging

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user
from app.core.clock import FixedClock, get_clock
from app.core.database import get_session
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

    @application.get("/_test/auth-boom")
    def _auth_boom(user: User = Depends(current_user)) -> None:
        raise RuntimeError(f"boom for user {user.id}")

    return TestClient(application, raise_server_exceptions=raise_server_exceptions)


def test_passwords_and_jwts_never_appear_in_application_logs(
    db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify passwords, password hashes, and JWTs are absent from logs across auth flows.

    Covers: TC-SEC-007, SEC-06, SEC-07, SRS §17.1.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    client = _make_client(db_session, clock, raise_server_exceptions=False)
    raw_password = "SuperSecretLogTestPass123"
    wrong_password = "WrongSecretLogTestPass999"
    bad_token = "invalid.secret.token.value"

    with caplog.at_level(logging.DEBUG):
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Log Test User",
                "email": "logtest@example.com",
                "password": raw_password,
            },
        )
        assert reg.status_code == 201

        bad_login = client.post(
            "/api/auth/login",
            json={"email": "logtest@example.com", "password": wrong_password},
        )
        assert bad_login.status_code == 401

        ok_login = client.post(
            "/api/auth/login",
            json={"email": "logtest@example.com", "password": raw_password},
        )
        assert ok_login.status_code == 200
        jwt_token = ok_login.json()["access_token"]

        events_resp = client.get(
            "/api/events",
            headers={"Authorization": f"Bearer {jwt_token}"},
        )
        assert events_resp.status_code == 200

        bad_auth_resp = client.get(
            "/api/events",
            headers={"Authorization": f"Bearer {bad_token}"},
        )
        assert bad_auth_resp.status_code == 401

        boom_resp = client.get(
            "/_test/auth-boom",
            headers={"Authorization": f"Bearer {jwt_token}"},
        )
        assert boom_resp.status_code == 500

    all_logs = "\n".join(
        record.getMessage() + (record.exc_text or "") for record in caplog.records
    )
    assert raw_password not in all_logs
    assert wrong_password not in all_logs
    assert "$argon2id$" not in all_logs
    assert jwt_token not in all_logs
    assert bad_token not in all_logs
