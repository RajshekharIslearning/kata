"""FastAPI authentication and role-authorization dependencies."""

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.errors import Forbidden, Unauthenticated
from app.core.security import decode_access_token
from app.users.models import User
from app.users.repository import get_user_by_id


def _extract_bearer_token(authorization: str | None) -> str:
    """Extract the JWT from a Bearer Authorization header, or raise 401."""
    if not authorization:
        raise Unauthenticated()
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise Unauthenticated()
    return parts[1]


def current_user(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    clock: Clock = Depends(get_clock),
) -> User:
    """Verify the Bearer JWT and load the corresponding user from PostgreSQL."""
    token = _extract_bearer_token(authorization)
    try:
        claims = decode_access_token(
            token,
            secret=settings.JWT_SECRET,
            now=clock.now(),
            algorithm=settings.JWT_ALGORITHM,
        )
        user_id = int(claims["sub"])
    except (ValueError, KeyError, TypeError) as exc:
        raise Unauthenticated() from exc

    user = get_user_by_id(session, user_id)
    if user is None:
        raise Unauthenticated()
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    """Ensure the authenticated user currently holds the 'admin' role in DB."""
    if user.role != "admin":
        raise Forbidden()
    return user
