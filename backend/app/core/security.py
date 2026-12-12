"""Password hashing, verification (Argon2id), and JWT helpers."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2id and a random per-password salt."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash safely."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


# Computed once at startup so unknown-email logins still pay the Argon2id cost.
DUMMY_PASSWORD_HASH: str = hash_password("dummy-password-for-timing-equalization")


def create_access_token(
    *,
    subject: str,
    secret: str,
    now: datetime,
    expires_minutes: int = 60,
    algorithm: str = "HS256",
) -> str:
    """Create a signed JWT access token with sub, iat, and exp claims."""
    issued_at = now.astimezone(UTC)
    expires_at = issued_at + timedelta(minutes=expires_minutes)
    payload = {
        "sub": subject,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(
    token: str,
    *,
    secret: str,
    now: datetime,
    algorithm: str = "HS256",
) -> dict[str, Any]:
    """Verify JWT signature and pinned algorithm, then check exp against now."""
    try:
        # Disable PyJWT wall-clock exp/iat checks so time is evaluated against injected Clock.
        claims = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={
                "verify_exp": False,
                "verify_iat": False,
                "require": ["sub", "iat", "exp"],
            },
        )
    except jwt.PyJWTError as exc:
        raise ValueError("Invalid access token.") from exc

    now_ts = int(now.astimezone(UTC).timestamp())
    iat = claims.get("iat")
    exp = claims.get("exp")
    if not isinstance(iat, (int, float)) or not isinstance(exp, (int, float)):
        raise TypeError("Invalid token claims.")
    if exp <= now_ts:
        raise ValueError("Access token has expired.")

    return claims
