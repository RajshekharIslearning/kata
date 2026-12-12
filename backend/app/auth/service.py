"""Application service for authentication use cases."""

from sqlalchemy.orm import Session

from app.auth.schemas import RegisterRequest
from app.core.security import hash_password
from app.users.models import User
from app.users.repository import create_user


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
