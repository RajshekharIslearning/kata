"""Metadata and constraint tests for the Booking SQLAlchemy model."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    String,
)
from sqlalchemy.sql.elements import UnaryExpression

from app.core.database import Base


def test_booking_model_maps_to_bookings_table_and_shared_base() -> None:
    """Verify Booking maps to 'bookings' and uses the shared Base metadata.

    Covers: SRS §15.3 Table bookings, §13.2 Models.
    """
    from app.bookings.models import Booking

    assert issubclass(Booking, Base)
    assert Booking.__tablename__ == "bookings"
    assert Booking.__table__.metadata is Base.metadata


def test_booking_model_columns_types_precision_and_nullability() -> None:
    """Verify Booking defines exact columns, types, precision/scale, and nullability.

    Covers: SRS §15.3 Table bookings, FR-BOOK-004.
    """
    from app.bookings.models import Booking

    cols = Booking.__table__.columns
    assert set(cols.keys()) == {
        "id",
        "user_id",
        "event_id",
        "tickets",
        "ticket_price_at_booking",
        "total_price",
        "status",
        "booked_at",
        "cancelled_at",
    }

    assert isinstance(cols["id"].type, BigInteger)
    assert cols["id"].nullable is False
    assert cols["id"].primary_key is True
    assert cols["id"].identity is not None

    assert isinstance(cols["user_id"].type, BigInteger)
    assert cols["user_id"].nullable is False

    assert isinstance(cols["event_id"].type, BigInteger)
    assert cols["event_id"].nullable is False

    assert isinstance(cols["tickets"].type, Integer)
    assert cols["tickets"].nullable is False

    assert isinstance(cols["ticket_price_at_booking"].type, Numeric)
    assert cols["ticket_price_at_booking"].type.precision == 10
    assert cols["ticket_price_at_booking"].type.scale == 2
    assert cols["ticket_price_at_booking"].nullable is False

    assert isinstance(cols["total_price"].type, Numeric)
    assert cols["total_price"].type.precision == 16
    assert cols["total_price"].type.scale == 2
    assert cols["total_price"].nullable is False

    assert isinstance(cols["status"].type, String)
    assert cols["status"].type.length == 10
    assert cols["status"].nullable is False

    assert isinstance(cols["booked_at"].type, DateTime)
    assert cols["booked_at"].type.timezone is True
    assert cols["booked_at"].nullable is False

    assert isinstance(cols["cancelled_at"].type, DateTime)
    assert cols["cancelled_at"].type.timezone is True
    assert cols["cancelled_at"].nullable is True


def test_booking_model_server_defaults() -> None:
    """Verify status and booked_at server defaults, and no defaults elsewhere.

    Covers: SRS §15.3 Table bookings.
    """
    from app.bookings.models import Booking

    cols = Booking.__table__.columns

    assert cols["status"].server_default is not None
    assert "confirmed" in str(cols["status"].server_default.arg)

    assert cols["booked_at"].server_default is not None
    assert "now()" in str(cols["booked_at"].server_default.arg).lower()

    for col_name in (
        "user_id",
        "event_id",
        "tickets",
        "ticket_price_at_booking",
        "total_price",
        "cancelled_at",
    ):
        assert cols[col_name].server_default is None


def test_booking_model_primary_key() -> None:
    """Verify pk_bookings primary key constraint covers id.

    Covers: SRS §15.3 Table bookings.
    """
    from app.bookings.models import Booking

    pk_constraints = [
        c for c in Booking.__table__.constraints if isinstance(c, PrimaryKeyConstraint)
    ]
    assert len(pk_constraints) == 1
    assert pk_constraints[0].name == "pk_bookings"
    assert [col.name for col in pk_constraints[0].columns] == ["id"]


def test_booking_model_foreign_keys_and_delete_restrictions() -> None:
    """Verify user_id and event_id foreign keys with ON DELETE RESTRICT.

    Covers: SRS §15.3 Table bookings, §15.4, BR-EVT-08, INV-4.
    """
    from app.bookings.models import Booking

    fks = {
        c.name: c
        for c in Booking.__table__.constraints
        if isinstance(c, ForeignKeyConstraint)
    }

    assert set(fks.keys()) == {
        "fk_bookings_user_id_users",
        "fk_bookings_event_id_events",
    }

    user_fk = fks["fk_bookings_user_id_users"]
    assert [col.name for col in user_fk.columns] == ["user_id"]
    assert [elem.target_fullname for elem in user_fk.elements] == ["users.id"]
    assert user_fk.ondelete == "RESTRICT"

    event_fk = fks["fk_bookings_event_id_events"]
    assert [col.name for col in event_fk.columns] == ["event_id"]
    assert [elem.target_fullname for elem in event_fk.elements] == ["events.id"]
    assert event_fk.ondelete == "RESTRICT"


def test_booking_model_check_constraints() -> None:
    """Verify all five named CHECK constraints and their SQL expressions.

    Covers: SRS §15.3 Table bookings, BR-BOOK-01, BR-BOOK-07, INV-3, INV-5.
    """
    from app.bookings.models import Booking

    checks = {
        c.name: " ".join(str(c.sqltext).lower().split())
        for c in Booking.__table__.constraints
        if isinstance(c, CheckConstraint)
    }

    assert "ck_bookings_tickets_positive" in checks
    assert "tickets >= 1" in checks["ck_bookings_tickets_positive"]

    assert "ck_bookings_unit_price_nonneg" in checks
    assert "ticket_price_at_booking >= 0" in checks["ck_bookings_unit_price_nonneg"]

    assert "ck_bookings_total_matches" in checks
    assert (
        "total_price = ticket_price_at_booking * tickets"
        in checks["ck_bookings_total_matches"]
    )

    assert "ck_bookings_status" in checks
    normalized_status = checks["ck_bookings_status"].replace(" ", "")
    assert "statusin('confirmed','cancelled')" in normalized_status

    assert "ck_bookings_cancelled_at_consistent" in checks
    assert (
        "(status = 'cancelled') = (cancelled_at is not null)"
        in checks["ck_bookings_cancelled_at_consistent"]
    )


def test_booking_model_indexes() -> None:
    """Verify ix_bookings_user_id_booked_at (user_id ASC, booked_at DESC) and ix_bookings_event_id.

    Covers: SRS §15.3 Table bookings.
    """
    from app.bookings.models import Booking

    indexes = {idx.name: idx for idx in Booking.__table__.indexes}
    assert set(indexes.keys()) == {
        "ix_bookings_user_id_booked_at",
        "ix_bookings_event_id",
    }

    my_bookings_idx = indexes["ix_bookings_user_id_booked_at"]
    assert len(my_bookings_idx.expressions) == 2
    first_expr, second_expr = my_bookings_idx.expressions
    assert getattr(first_expr, "name", None) == "user_id"
    assert isinstance(second_expr, UnaryExpression)
    assert getattr(second_expr.element, "name", None) == "booked_at"
    assert "desc" in str(second_expr).lower()

    event_idx = indexes["ix_bookings_event_id"]
    assert [col.name for col in event_idx.columns] == ["event_id"]
