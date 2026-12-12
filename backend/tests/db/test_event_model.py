"""Metadata and constraint tests for the Event SQLAlchemy model."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
)

from app.core.database import Base


def test_event_model_maps_to_events_table_and_shared_base() -> None:
    """Verify Event maps to 'events' and uses the shared Base metadata.

    Covers: SRS §15.2 Table events, §13.2 Models.
    """
    from app.events.models import Event

    assert issubclass(Event, Base)
    assert Event.__tablename__ == "events"
    assert Event.__table__.metadata is Base.metadata


def test_event_model_columns_types_lengths_and_nullability() -> None:
    """Verify Event defines exact columns, types, precision/scale, and NOT NULL.

    Covers: SRS §15.2 Table events, FR-EVENT-007.
    """
    from app.events.models import Event

    cols = Event.__table__.columns
    assert set(cols.keys()) == {
        "id",
        "event_code",
        "name",
        "venue",
        "category",
        "starts_at",
        "ticket_price",
        "capacity",
        "seats_available",
        "created_at",
        "updated_at",
    }

    assert isinstance(cols["id"].type, BigInteger)
    assert cols["id"].nullable is False
    assert cols["id"].primary_key is True
    assert cols["id"].identity is not None

    assert isinstance(cols["event_code"].type, String)
    assert cols["event_code"].type.length == 30
    assert cols["event_code"].nullable is False

    assert isinstance(cols["name"].type, String)
    assert cols["name"].type.length == 150
    assert cols["name"].nullable is False

    assert isinstance(cols["venue"].type, String)
    assert cols["venue"].type.length == 200
    assert cols["venue"].nullable is False

    assert isinstance(cols["category"].type, String)
    assert cols["category"].type.length == 20
    assert cols["category"].nullable is False

    assert isinstance(cols["starts_at"].type, DateTime)
    assert cols["starts_at"].type.timezone is True
    assert cols["starts_at"].nullable is False

    assert isinstance(cols["ticket_price"].type, Numeric)
    assert cols["ticket_price"].type.precision == 10
    assert cols["ticket_price"].type.scale == 2
    assert cols["ticket_price"].nullable is False

    assert isinstance(cols["capacity"].type, Integer)
    assert cols["capacity"].nullable is False

    assert isinstance(cols["seats_available"].type, Integer)
    assert cols["seats_available"].nullable is False

    assert isinstance(cols["created_at"].type, DateTime)
    assert cols["created_at"].type.timezone is True
    assert cols["created_at"].nullable is False

    assert isinstance(cols["updated_at"].type, DateTime)
    assert cols["updated_at"].type.timezone is True
    assert cols["updated_at"].nullable is False


def test_event_model_server_defaults() -> None:
    """Verify only created_at and updated_at define database server defaults.

    Covers: SRS §15.2 Table events.
    """
    from app.events.models import Event

    cols = Event.__table__.columns

    assert cols["created_at"].server_default is not None
    assert "now()" in str(cols["created_at"].server_default.arg).lower()

    assert cols["updated_at"].server_default is not None
    assert "now()" in str(cols["updated_at"].server_default.arg).lower()

    for col_name in (
        "event_code",
        "name",
        "venue",
        "category",
        "starts_at",
        "ticket_price",
        "capacity",
        "seats_available",
    ):
        assert cols[col_name].server_default is None


def test_event_model_primary_key_and_unique_code_constraint() -> None:
    """Verify pk_events and uq_events_event_code constraints are present.

    Covers: SRS §15.2 Table events, BR-EVT-01, INV-6.
    """
    from app.events.models import Event

    constraints = Event.__table__.constraints

    pk_constraints = [c for c in constraints if isinstance(c, PrimaryKeyConstraint)]
    assert len(pk_constraints) == 1
    assert pk_constraints[0].name == "pk_events"
    assert [col.name for col in pk_constraints[0].columns] == ["id"]

    uq_constraints = {
        c.name: [col.name for col in c.columns]
        for c in constraints
        if isinstance(c, UniqueConstraint)
    }
    assert uq_constraints.get("uq_events_event_code") == ["event_code"]


def test_event_model_check_constraints() -> None:
    """Verify all eight named CHECK constraints and their SQL expressions.

    Covers: SRS §15.2 Table events, BR-EVT-02, BR-EVT-04, BR-EVT-05, INV-1.
    """
    from app.events.models import Event

    checks = {
        c.name: str(c.sqltext)
        for c in Event.__table__.constraints
        if isinstance(c, CheckConstraint)
    }

    assert "ck_events_code_format" in checks
    assert (
        "event_code ~ '^[A-Z0-9][A-Z0-9_-]{2,29}$'" in checks["ck_events_code_format"]
    )

    assert "ck_events_name_not_blank" in checks
    assert "length(btrim(name)) > 0" in checks["ck_events_name_not_blank"].lower()

    assert "ck_events_venue_not_blank" in checks
    assert "length(btrim(venue)) > 0" in checks["ck_events_venue_not_blank"].lower()

    assert "ck_events_category" in checks
    normalized_cat = checks["ck_events_category"].replace(" ", "").lower()
    assert (
        "categoryin('concert','conference','sports','theatre','other')"
        in normalized_cat
    )

    assert "ck_events_price_range" in checks
    price_sql = " ".join(checks["ck_events_price_range"].lower().split())
    assert "ticket_price >= 0 and ticket_price <= 1000000" in price_sql

    assert "ck_events_capacity_range" in checks
    cap_sql = " ".join(checks["ck_events_capacity_range"].lower().split())
    assert "capacity between 1 and 1000000" in cap_sql

    assert "ck_events_seats_nonneg" in checks
    assert "seats_available >= 0" in " ".join(
        checks["ck_events_seats_nonneg"].lower().split()
    )

    assert "ck_events_seats_le_capacity" in checks
    assert "seats_available <= capacity" in " ".join(
        checks["ck_events_seats_le_capacity"].lower().split()
    )


def test_event_model_starts_at_index() -> None:
    """Verify ix_events_starts_at exists and indexes only starts_at.

    Covers: SRS §15.2 Table events.
    """
    from app.events.models import Event

    indexes = {
        idx.name: [col.name for col in idx.columns] for idx in Event.__table__.indexes
    }
    assert indexes == {"ix_events_starts_at": ["starts_at"]}
