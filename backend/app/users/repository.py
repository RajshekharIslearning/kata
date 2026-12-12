"""Database persistence operations for User accounts."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import EmailAlreadyRegistered
from app.users.models import User


def get_user_by_id(session: Session, user_id: int) -> User | None:
    """Fetch a user by primary key, or return None."""
    return session.get(User, user_id)


def get_user_by_email(session: Session, email: str) -> User | None:
    """Fetch a user by normalized lowercase email, or return None."""
    normalized = email.strip().lower()
    return session.scalar(select(User).where(User.email == normalized))


def create_user(
    session: Session,
    *,
    name: str,
    email: str,
    password_hash: str,
) -> User:
    """Insert a new user with role 'user', mapping uq_users_email to 409."""
    user = User(
        name=name.strip(),
        email=email.strip().lower(),
        password_hash=password_hash,
        role="user",
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        diag = getattr(exc.orig, "diag", None)
        if getattr(diag, "constraint_name", None) == "uq_users_email":
            raise EmailAlreadyRegistered() from exc
        raise
    return user
