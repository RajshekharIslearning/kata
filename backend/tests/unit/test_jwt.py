"""Unit tests for JWT creation/decoding and login dummy-hash verification."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.core.clock import FixedClock


def test_jwt_create_and_decode_round_trip() -> None:
    """Verify create_access_token encodes sub/iat/exp and decode_access_token reads them.

    Covers: TC-AUTH-018, SEC-02, SEC-03, FR-AUTH-002.
    """
    from app.core.security import create_access_token, decode_access_token

    secret = "a" * 32
    now = datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    token = create_access_token(
        subject="42",
        secret=secret,
        now=now,
        expires_minutes=60,
    )
    claims = decode_access_token(token, secret=secret, now=now)

    assert claims["sub"] == "42"
    assert claims["iat"] == int(now.timestamp())
    assert claims["exp"] == int((now + timedelta(minutes=60)).timestamp())


def test_jwt_decode_rejects_wrong_secret() -> None:
    """Verify decode_access_token rejects a token signed with a different secret.

    Covers: TC-AUTH-018, SEC-02.
    """
    from app.core.security import create_access_token, decode_access_token

    now = datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    token = create_access_token(
        subject="42",
        secret="a" * 32,
        now=now,
        expires_minutes=60,
    )

    with pytest.raises(ValueError):
        decode_access_token(token, secret="b" * 32, now=now)


def test_jwt_decode_rejects_expired_token_at_boundary() -> None:
    """Verify token validity before expiry and rejection at exact expiry using FixedClock.

    Covers: TC-AUTH-018, SEC-03, SRS §12.4.
    """
    from app.core.security import create_access_token, decode_access_token

    secret = "a" * 32
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    token = create_access_token(
        subject="42",
        secret=secret,
        now=clock.now(),
        expires_minutes=60,
    )

    clock.advance(timedelta(minutes=59, seconds=59))
    claims = decode_access_token(token, secret=secret, now=clock.now())
    assert claims["sub"] == "42"

    clock.advance(timedelta(seconds=1))
    with pytest.raises(ValueError):
        decode_access_token(token, secret=secret, now=clock.now())


def test_login_unknown_email_verifies_dummy_hash(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify unknown-email login still invokes verify_password against a dummy hash.

    Covers: TC-AUTH-021, SEC-12, FR-AUTH-002.
    """
    import app.auth.service as auth_service
    from app.auth.schemas import LoginRequest
    from app.auth.service import login_user
    from app.core.config import Settings
    from app.core.errors import InvalidCredentials

    calls: list[tuple[str, str]] = []

    def spy_verify(password: str, password_hash: str) -> bool:
        calls.append((password, password_hash))
        return False

    monkeypatch.setattr(auth_service, "verify_password", spy_verify)
    clock = FixedClock()
    settings = Settings()

    with pytest.raises(InvalidCredentials):
        login_user(
            db_session,
            LoginRequest(email="nobody@example.com", password="SomePassword123"),
            settings=settings,
            clock=clock,
        )

    assert len(calls) == 1
    assert calls[0][0] == "SomePassword123"
    assert calls[0][1].startswith("$argon2id$")
