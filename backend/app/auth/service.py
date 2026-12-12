"""Application service for authentication use cases."""

from sqlalchemy.orm import Session

from app.auth.schemas import LoginRequest, RegisterRequest
from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import InvalidCredentials
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.users.models import User
from app.users.repository import create_user, get_user_by_email


def register_user(session: Session, payload: RegisterRequest) -> User:
    """Hash the password, persist a new user, and commit the transaction."""
    password_hash = hash_password(payload.password)
    user = create_user(
        session,
        name=payload.name,
        email=payload.email,
        password_hash=password_hash,
    )
    session.commit()
    session.refresh(user)
    return user


def login_user(
    session: Session,
    payload: LoginRequest,
    *,
    settings: Settings,
    clock: Clock,
) -> tuple[str, int, User]:
    """Authenticate credentials and return (access_token, expires_in, user)."""
    user = get_user_by_email(session, payload.email)
    if user is None:
        # Run Argon2id verification against a dummy hash to equalise timing.
        verify_password(payload.password, DUMMY_PASSWORD_HASH)
        raise InvalidCredentials()

    if not verify_password(payload.password, user.password_hash):
        raise InvalidCredentials()

    token = create_access_token(
        subject=str(user.id),
        secret=settings.JWT_SECRET,
        now=clock.now(),
        expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        algorithm=settings.JWT_ALGORITHM,
    )
    expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return token, expires_in, user
