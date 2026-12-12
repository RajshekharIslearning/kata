"""Integration tests for current_user and require_admin dependencies (TC-AUTH-010..017)."""

import base64
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.clock import FixedClock, get_clock
from app.core.config import Settings
from app.core.database import get_session
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.users.models import User


class _ProbeBody(BaseModel):
    count: int


def _make_probe_client(db_session: Session, fixed_clock: FixedClock) -> TestClient:
    """Build a test app with /_probe/protected and /_probe/admin routes."""
    from app.auth.dependencies import current_user, require_admin

    application = create_app()
    application.dependency_overrides[get_session] = lambda: db_session
    application.dependency_overrides[get_clock] = lambda: fixed_clock

    @application.post("/_probe/protected")
    def _protected_probe(
        body: _ProbeBody,
        user: User = Depends(current_user),
    ) -> dict[str, object]:
        return {"user_id": user.id, "role": user.role, "count": body.count}

    @application.post("/_probe/admin")
    def _admin_probe(
        body: _ProbeBody,
        admin: User = Depends(require_admin),
    ) -> dict[str, object]:
        return {"user_id": admin.id, "role": admin.role, "count": body.count}

    return TestClient(application)


def _create_user(
    db_session: Session, *, email: str = "user@example.com", role: str = "user"
) -> User:
    user = User(
        name="Test User",
        email=email,
        password_hash=hash_password("SecurePass123"),
        role=role,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _mint_token(user_id: int, clock: FixedClock, *, secret: str | None = None) -> str:
    return create_access_token(
        subject=str(user_id),
        secret=secret or Settings().JWT_SECRET,
        now=clock.now(),
        expires_minutes=60,
    )


def _assert_unauthenticated(response: object) -> None:
    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"
    body = response.json()
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "UNAUTHENTICATED"
    assert body["error"]["details"] == []
    assert body["error"]["request_id"]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer not.a.valid.jwt"},
    ],
)
def test_missing_wrong_scheme_or_malformed_token_returns_401(
    db_session: Session, headers: dict[str, str]
) -> None:
    """Verify missing, non-Bearer, or malformed Authorization headers return 401.

    Covers: FR-AUTH-003, TC-AUTH-010, SRS §18.1.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)

    response = client.post("/_probe/protected", json={"count": 1}, headers=headers)
    _assert_unauthenticated(response)


def test_expired_token_returns_401_using_injected_clock(
    db_session: Session,
) -> None:
    """Verify an expired JWT is rejected with 401 UNAUTHENTICATED.

    Covers: FR-AUTH-003, TC-AUTH-011, SRS §12.4.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)
    user = _create_user(db_session)
    token = _mint_token(user.id, clock)

    clock.advance(timedelta(minutes=60))
    response = client.post(
        "/_probe/protected",
        json={"count": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    _assert_unauthenticated(response)


def test_wrong_secret_and_alg_none_tokens_return_401(db_session: Session) -> None:
    """Verify tokens signed with wrong secret or alg=none return 401 UNAUTHENTICATED.

    Covers: FR-AUTH-003, TC-AUTH-012, SEC-02.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)
    user = _create_user(db_session)

    wrong_secret_token = _mint_token(user.id, clock, secret="wrong-secret-" + "x" * 32)
    resp_wrong = client.post(
        "/_probe/protected",
        json={"count": 1},
        headers={"Authorization": f"Bearer {wrong_secret_token}"},
    )
    _assert_unauthenticated(resp_wrong)

    header_b64 = (
        base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode())
        .rstrip(b"=")
        .decode()
    )
    payload_b64 = (
        base64.urlsafe_b64encode(
            json.dumps(
                {
                    "sub": str(user.id),
                    "iat": int(clock.now().timestamp()),
                    "exp": int((clock.now() + timedelta(minutes=60)).timestamp()),
                }
            ).encode()
        )
        .rstrip(b"=")
        .decode()
    )
    alg_none_token = f"{header_b64}.{payload_b64}."

    resp_none = client.post(
        "/_probe/protected",
        json={"count": 1},
        headers={"Authorization": f"Bearer {alg_none_token}"},
    )
    _assert_unauthenticated(resp_none)


def test_deleted_user_token_returns_401(db_session: Session) -> None:
    """Verify a valid token for a deleted user returns 401 UNAUTHENTICATED.

    Covers: FR-AUTH-003, TC-AUTH-013.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)
    user = _create_user(db_session)
    token = _mint_token(user.id, clock)

    db_session.delete(user)
    db_session.commit()

    response = client.post(
        "/_probe/protected",
        json={"count": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    _assert_unauthenticated(response)


def test_regular_user_on_admin_route_returns_403_and_admin_succeeds(
    db_session: Session,
) -> None:
    """Verify non-admin receives 403 FORBIDDEN while admin succeeds and DB role is checked.

    Covers: FR-AUTH-004, TC-AUTH-014, SEC-04.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)
    regular = _create_user(db_session, email="regular@example.com", role="user")
    admin = _create_user(db_session, email="admin@example.com", role="admin")

    regular_resp = client.post(
        "/_probe/admin",
        json={"count": 2},
        headers={"Authorization": f"Bearer {_mint_token(regular.id, clock)}"},
    )
    assert regular_resp.status_code == 403
    assert regular_resp.json()["error"]["code"] == "FORBIDDEN"

    admin_token = _mint_token(admin.id, clock)
    admin_resp = client.post(
        "/_probe/admin",
        json={"count": 2},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["role"] == "admin"

    # Demote admin in DB; existing token must immediately lose admin privileges.
    admin.role = "user"
    db_session.commit()
    demoted_resp = client.post(
        "/_probe/admin",
        json={"count": 2},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert demoted_resp.status_code == 403
    assert demoted_resp.json()["error"]["code"] == "FORBIDDEN"


def test_unauthenticated_with_invalid_body_returns_401_not_422(
    db_session: Session,
) -> None:
    """Verify authentication runs before request body validation (401 before 422).

    Covers: FR-AUTH-003, TC-AUTH-015, SRS §12.3.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)

    response = client.post("/_probe/protected", json={"count": "not-an-int"})
    _assert_unauthenticated(response)


def test_non_admin_with_invalid_body_returns_403_not_422(
    db_session: Session,
) -> None:
    """Verify admin role authorization runs before body validation (403 before 422).

    Covers: FR-AUTH-004, TC-AUTH-016, SRS §12.3.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)
    regular = _create_user(db_session, email="regular@example.com", role="user")
    token = _mint_token(regular.id, clock)

    response = client.post(
        "/_probe/admin",
        json={"count": "not-an-int"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_auth_error_responses_never_expose_secrets_or_tokens(
    db_session: Session,
) -> None:
    """Verify 401 and 403 responses never leak password, password_hash, or JWT text.

    Covers: TC-AUTH-017, SEC-11.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    client = _make_probe_client(db_session, clock)
    user = _create_user(db_session, email="safe@example.com", role="user")
    token = _mint_token(user.id, clock)

    bad_token = token[:-4] + "XXXX"
    resp_401 = client.post(
        "/_probe/protected",
        json={"count": 1},
        headers={"Authorization": f"Bearer {bad_token}"},
    )
    resp_403 = client.post(
        "/_probe/admin",
        json={"count": 1},
        headers={"Authorization": f"Bearer {token}"},
    )

    for resp in (resp_401, resp_403):
        assert "SecurePass123" not in resp.text
        assert user.password_hash not in resp.text
        assert token not in resp.text
        assert bad_token not in resp.text
