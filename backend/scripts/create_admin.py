"""CLI script to create or promote an admin user idempotently (FR-ADMIN-003)."""

import argparse
import getpass
import os
import sys
from collections.abc import Sequence

from pydantic import ValidationError
from sqlalchemy.orm import sessionmaker

from app.auth.schemas import RegisterRequest
from app.core.config import Settings
from app.core.database import create_db_engine
from app.core.security import hash_password
from app.users.models import User
from app.users.repository import get_user_by_email


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse --email and --name CLI flags (never accepts a password flag)."""
    parser = argparse.ArgumentParser(
        description="Create or promote an admin user idempotently."
    )
    parser.add_argument("--email", required=True, help="Admin email address.")
    parser.add_argument("--name", required=True, help="Admin display name.")
    return parser.parse_args(argv)


def _read_password() -> str:
    """Read admin password from ADMIN_PASSWORD env var or interactive prompt."""
    env_password = os.environ.get("ADMIN_PASSWORD")
    if env_password is not None:
        return env_password
    return getpass.getpass("Admin password: ")


def _validate_inputs(name: str, email: str, password: str) -> RegisterRequest:
    """Validate admin inputs using the same rules as user registration."""
    return RegisterRequest(name=name, email=email, password=password)


def upsert_admin(*, name: str, email: str, password: str) -> None:
    """Create a new admin or promote an existing user without overwriting credentials."""
    validated = _validate_inputs(name, email, password)

    engine = create_db_engine(Settings().DATABASE_URL)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        with session_factory.begin() as session:
            user = get_user_by_email(session, validated.email)
            if user is None:
                user = User(
                    name=validated.name,
                    email=validated.email,
                    password_hash=hash_password(validated.password),
                    role="admin",
                )
                session.add(user)
            elif user.role != "admin":
                user.role = "admin"
    finally:
        engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for admin provisioning."""
    args = _parse_args(argv)
    password = _read_password()
    try:
        upsert_admin(name=args.name, email=args.email, password=password)
    except ValidationError as exc:
        for err in exc.errors():
            field = ".".join(str(part) for part in err.get("loc", ())) or "input"
            print(
                f"Invalid {field}: {err.get('msg', 'Invalid value')}", file=sys.stderr
            )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
