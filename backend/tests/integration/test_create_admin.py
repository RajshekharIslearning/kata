"""Integration tests for python -m scripts.create_admin (FR-ADMIN-003, TC-ADMIN-006)."""

import getpass
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.users.models import User

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _run_create_admin(
    args: list[str],
    *,
    test_database_url: str,
    admin_password: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run `python -m scripts.create_admin` against the validated test database."""
    env = os.environ.copy()
    env["DATABASE_URL"] = test_database_url
    if admin_password is None:
        env.pop("ADMIN_PASSWORD", None)
    else:
        env["ADMIN_PASSWORD"] = admin_password

    return subprocess.run(
        [sys.executable, "-m", "scripts.create_admin", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_create_admin_creates_new_admin_from_env_password(
    db_session: Session, test_database_url: str
) -> None:
    """Verify create_admin creates a new admin with an Argon2id password hash.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    result = _run_create_admin(
        ["--email", "  Admin@Example.COM ", "--name", "Site Admin"],
        test_database_url=test_database_url,
        admin_password="StrongPass123",
    )

    assert result.returncode == 0, result.stderr
    user = db_session.scalar(select(User).where(User.email == "admin@example.com"))
    assert user is not None
    assert user.name == "Site Admin"
    assert user.role == "admin"
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password("StrongPass123", user.password_hash) is True


def test_create_admin_promotes_existing_regular_user(
    db_session: Session, test_database_url: str
) -> None:
    """Verify create_admin promotes an existing user to role 'admin'.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    existing = User(
        name="Regular User",
        email="promote@example.com",
        password_hash=hash_password("OldPass123"),
        role="user",
    )
    db_session.add(existing)
    db_session.commit()

    result = _run_create_admin(
        ["--email", "promote@example.com", "--name", "Promoted Admin"],
        test_database_url=test_database_url,
        admin_password="NewStrongPass123",
    )

    assert result.returncode == 0, result.stderr
    db_session.expire_all()
    updated = db_session.scalar(select(User).where(User.email == "promote@example.com"))
    assert updated is not None
    assert updated.role == "admin"
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_create_admin_is_idempotent_on_repeated_runs(
    db_session: Session, test_database_url: str
) -> None:
    """Verify running create_admin repeatedly does not create duplicate users.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    first = _run_create_admin(
        ["--email", "admin@example.com", "--name", "Site Admin"],
        test_database_url=test_database_url,
        admin_password="StrongPass123",
    )
    second = _run_create_admin(
        ["--email", "ADMIN@example.com", "--name", "Site Admin"],
        test_database_url=test_database_url,
        admin_password="StrongPass123",
    )

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_create_admin_reads_password_from_interactive_prompt_when_env_unset(
    db_session: Session,
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify create_admin prompts interactively via getpass when ADMIN_PASSWORD is unset.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    from scripts.create_admin import main

    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": "PromptPass123")

    exit_code = main(["--email", "prompt@example.com", "--name", "Prompt Admin"])

    assert exit_code == 0
    user = db_session.scalar(select(User).where(User.email == "prompt@example.com"))
    assert user is not None
    assert user.role == "admin"
    assert verify_password("PromptPass123", user.password_hash) is True


def test_create_admin_rejects_password_cli_argument(
    db_session: Session, test_database_url: str
) -> None:
    """Verify --password is never accepted as a CLI argument.

    Covers: FR-ADMIN-003.
    """
    result = _run_create_admin(
        [
            "--email",
            "admin@example.com",
            "--name",
            "Site Admin",
            "--password",
            "SecretPass123",
        ],
        test_database_url=test_database_url,
    )

    assert result.returncode != 0
    assert "--password" in result.stderr
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_create_admin_rejects_invalid_email(
    db_session: Session, test_database_url: str
) -> None:
    """Verify invalid email causes a non-zero exit and creates no user.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    result = _run_create_admin(
        ["--email", "not-an-email", "--name", "Site Admin"],
        test_database_url=test_database_url,
        admin_password="StrongPass123",
    )

    assert result.returncode != 0
    assert "No module named" not in result.stderr
    assert "email" in result.stderr.lower()
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_create_admin_rejects_weak_password(
    db_session: Session, test_database_url: str
) -> None:
    """Verify password shorter than 8 characters causes a non-zero exit.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    result = _run_create_admin(
        ["--email", "admin@example.com", "--name", "Site Admin"],
        test_database_url=test_database_url,
        admin_password="short77",
    )

    assert result.returncode != 0
    assert "No module named" not in result.stderr
    assert "password" in result.stderr.lower()
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_create_admin_promotes_existing_user_preserving_name_and_password_hash(
    db_session: Session, test_database_url: str
) -> None:
    """Verify promoting an existing regular user changes only role to 'admin'.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    original_hash = hash_password("OriginalPass123")
    existing = User(
        name="Original Name",
        email="keepdata@example.com",
        password_hash=original_hash,
        role="user",
    )
    db_session.add(existing)
    db_session.commit()

    result = _run_create_admin(
        ["--email", "keepdata@example.com", "--name", "Different Name"],
        test_database_url=test_database_url,
        admin_password="DifferentPass123",
    )

    assert result.returncode == 0, result.stderr
    db_session.expire_all()
    updated = db_session.scalar(
        select(User).where(User.email == "keepdata@example.com")
    )
    assert updated is not None
    assert updated.role == "admin"
    assert updated.name == "Original Name"
    assert updated.password_hash == original_hash


def test_create_admin_existing_admin_is_noop_preserving_name_and_password_hash(
    db_session: Session, test_database_url: str
) -> None:
    """Verify running create_admin for an existing admin is a true no-op.

    Covers: FR-ADMIN-003, TC-ADMIN-006.
    """
    original_hash = hash_password("AdminPass123")
    existing = User(
        name="Original Admin",
        email="existingadmin@example.com",
        password_hash=original_hash,
        role="admin",
    )
    db_session.add(existing)
    db_session.commit()

    result = _run_create_admin(
        ["--email", "existingadmin@example.com", "--name", "Renamed Admin"],
        test_database_url=test_database_url,
        admin_password="DifferentPass123",
    )

    assert result.returncode == 0, result.stderr
    db_session.expire_all()
    unchanged = db_session.scalar(
        select(User).where(User.email == "existingadmin@example.com")
    )
    assert unchanged is not None
    assert unchanged.role == "admin"
    assert unchanged.name == "Original Admin"
    assert unchanged.password_hash == original_hash
    assert db_session.scalar(select(func.count()).select_from(User)) == 1
