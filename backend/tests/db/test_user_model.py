"""Metadata and constraint tests for the User SQLAlchemy model."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
)

from app.core.database import Base


def test_user_model_maps_to_users_table_and_shared_base() -> None:
    """Verify User maps to 'users' and uses the shared Base metadata.

    Covers: SRS §15.1 Table users, §13.2 Models.
    """
    from app.users.models import User

    assert issubclass(User, Base)
    assert User.__tablename__ == "users"
    assert User.__table__.metadata is Base.metadata


def test_user_model_columns_types_lengths_and_nullability() -> None:
    """Verify User defines exact columns, types, lengths, and NOT NULL rules.

    Covers: SRS §15.1 Table users, FR-AUTH-001.
    """
    from app.users.models import User

    cols = User.__table__.columns
    assert set(cols.keys()) == {
        "id",
        "name",
        "email",
        "password_hash",
        "role",
        "created_at",
    }

    assert isinstance(cols["id"].type, BigInteger)
    assert cols["id"].nullable is False
    assert cols["id"].primary_key is True
    assert cols["id"].identity is not None

    assert isinstance(cols["name"].type, String)
    assert cols["name"].type.length == 100
    assert cols["name"].nullable is False

    assert isinstance(cols["email"].type, String)
    assert cols["email"].type.length == 254
    assert cols["email"].nullable is False

    assert isinstance(cols["password_hash"].type, String)
    assert cols["password_hash"].type.length == 255
    assert cols["password_hash"].nullable is False

    assert isinstance(cols["role"].type, String)
    assert cols["role"].type.length == 10
    assert cols["role"].nullable is False

    assert isinstance(cols["created_at"].type, DateTime)
    assert cols["created_at"].type.timezone is True
    assert cols["created_at"].nullable is False


def test_user_model_server_defaults() -> None:
    """Verify role and created_at define the expected database server defaults.

    Covers: SRS §15.1 Table users.
    """
    from app.users.models import User

    cols = User.__table__.columns

    assert cols["role"].server_default is not None
    assert "user" in str(cols["role"].server_default.arg)

    assert cols["created_at"].server_default is not None
    assert "now()" in str(cols["created_at"].server_default.arg).lower()


def test_user_model_primary_key_and_unique_email_constraint() -> None:
    """Verify pk_users and uq_users_email constraints are present.

    Covers: SRS §15.1 Table users, INV-6.
    """
    from app.users.models import User

    constraints = User.__table__.constraints

    pk_constraints = [c for c in constraints if isinstance(c, PrimaryKeyConstraint)]
    assert len(pk_constraints) == 1
    assert pk_constraints[0].name == "pk_users"
    assert [col.name for col in pk_constraints[0].columns] == ["id"]

    uq_constraints = {
        c.name: [col.name for col in c.columns]
        for c in constraints
        if isinstance(c, UniqueConstraint)
    }
    assert uq_constraints.get("uq_users_email") == ["email"]


def test_user_model_check_constraints() -> None:
    """Verify the three named CHECK constraints and their SQL expressions.

    Covers: SRS §15.1 Table users, FR-AUTH-001, FR-AUTH-004.
    """
    from app.users.models import User

    checks = {
        c.name: str(c.sqltext)
        for c in User.__table__.constraints
        if isinstance(c, CheckConstraint)
    }

    assert "ck_users_email_lowercase" in checks
    assert "email = lower(email)" in checks["ck_users_email_lowercase"].lower()

    assert "ck_users_name_not_blank" in checks
    assert "length(btrim(name)) > 0" in checks["ck_users_name_not_blank"].lower()

    assert "ck_users_role" in checks
    normalized_role_expr = checks["ck_users_role"].replace(" ", "").lower()
    assert "rolein('user','admin')" in normalized_role_expr
