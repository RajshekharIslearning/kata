"""PostgreSQL constraint tests proving schema enforcement (TC-DB-001..007)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.events.models import Event
from app.users.models import User


def _insert_user(
    session: Session,
    *,
    name: str = "Alice",
    email: str = "alice@example.com",
    role: str = "user",
) -> User:
    user = User(
        name=name,
        email=email,
        password_hash="argon2id$dummyhash",
        role=role,
    )
    session.add(user)
    session.commit()
    return user


def _insert_event(
    session: Session,
    *,
    event_code: str = "CONF-2027",
    capacity: int = 100,
    seats_available: int = 100,
    ticket_price: Decimal = Decimal("25.00"),
) -> Event:
    event = Event(
        event_code=event_code,
        name="Tech Conf",
        venue="Main Hall",
        category="conference",
        starts_at=datetime(2030, 5, 1, 10, 0, tzinfo=UTC),
        ticket_price=ticket_price,
        capacity=capacity,
        seats_available=seats_available,
    )
    session.add(event)
    session.commit()
    return event


def _constraint_name(exc: IntegrityError) -> str:
    diag = getattr(exc.orig, "diag", None)
    return (getattr(diag, "constraint_name", None) or "") if diag else ""


def test_duplicate_user_email_rejected(db_session: Session) -> None:
    """Verify PostgreSQL rejects duplicate user email via uq_users_email.

    Covers: TC-DB-004, INV-6, SRS §15.1.
    """
    _insert_user(db_session, email="dup@example.com")
    db_session.add(
        User(
            name="Bob",
            email="dup@example.com",
            password_hash="argon2id$dummyhash",
            role="user",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "uq_users_email"


def test_invalid_user_role_rejected(db_session: Session) -> None:
    """Verify PostgreSQL rejects invalid user role via ck_users_role.

    Covers: SRS §15.1, FR-AUTH-004.
    """
    db_session.add(
        User(
            name="Super",
            email="super@example.com",
            password_hash="argon2id$dummyhash",
            role="superuser",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_users_role"


def test_user_uppercase_email_and_blank_name_rejected(db_session: Session) -> None:
    """Verify ck_users_email_lowercase and ck_users_name_not_blank reject bad rows.

    Covers: SRS §15.1, FR-AUTH-001.
    """
    db_session.add(
        User(
            name="Alice",
            email="Upper@example.com",
            password_hash="argon2id$dummyhash",
            role="user",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_users_email_lowercase"
    db_session.rollback()

    db_session.add(
        User(
            name="   ",
            email="blank@example.com",
            password_hash="argon2id$dummyhash",
            role="user",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_users_name_not_blank"


def test_invalid_event_code_format_rejected(db_session: Session) -> None:
    """Verify PostgreSQL rejects malformed event_code via ck_events_code_format.

    Covers: SRS §15.2, BR-EVT-02.
    """
    with pytest.raises(IntegrityError) as exc_info:
        _insert_event(db_session, event_code="bad code")
    assert _constraint_name(exc_info.value) == "ck_events_code_format"


def test_duplicate_event_code_rejected(db_session: Session) -> None:
    """Verify PostgreSQL rejects duplicate event_code via uq_events_event_code.

    Covers: TC-DB-004, INV-6, SRS §15.2.
    """
    _insert_event(db_session, event_code="SAME-CODE")
    with pytest.raises(IntegrityError) as exc_info:
        _insert_event(db_session, event_code="SAME-CODE")
    assert _constraint_name(exc_info.value) == "uq_events_event_code"


def test_invalid_event_capacity_and_seats_rejected(db_session: Session) -> None:
    """Verify seats_available < 0, seats > capacity, and out-of-range capacity fail.

    Covers: TC-DB-001, TC-DB-002, TC-DB-003, INV-1, SRS §15.2.
    """
    with pytest.raises(IntegrityError) as exc_info:
        _insert_event(
            db_session, event_code="NEG-SEATS", capacity=10, seats_available=-1
        )
    assert _constraint_name(exc_info.value) == "ck_events_seats_nonneg"
    db_session.rollback()

    with pytest.raises(IntegrityError) as exc_info:
        _insert_event(
            db_session, event_code="OVER-CAP", capacity=10, seats_available=11
        )
    assert _constraint_name(exc_info.value) == "ck_events_seats_le_capacity"
    db_session.rollback()

    with pytest.raises(IntegrityError) as exc_info:
        _insert_event(db_session, event_code="ZERO-CAP", capacity=0, seats_available=0)
    assert _constraint_name(exc_info.value) == "ck_events_capacity_range"


def test_invalid_booking_ticket_quantity_rejected(db_session: Session) -> None:
    """Verify PostgreSQL rejects tickets < 1 via ck_bookings_tickets_positive.

    Covers: TC-DB-005, INV-3, SRS §15.3.
    """
    user = _insert_user(db_session)
    event = _insert_event(db_session)
    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=0,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("0.00"),
            status="confirmed",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_bookings_tickets_positive"


def test_invalid_booking_status_rejected(db_session: Session) -> None:
    """Verify PostgreSQL rejects unknown booking status via ck_bookings_status.

    Covers: TC-DB-006, BR-BOOK-07, SRS §15.3.
    """
    user = _insert_user(db_session)
    event = _insert_event(db_session)
    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=2,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("50.00"),
            status="pending",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_bookings_status"


def test_booking_total_price_consistency_enforced(db_session: Session) -> None:
    """Verify total_price != unit * tickets fails via ck_bookings_total_matches.

    Covers: TC-DB-005, INV-3, SRS §15.3.
    """
    user = _insert_user(db_session)
    event = _insert_event(db_session)
    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=3,
            ticket_price_at_booking=Decimal("19.99"),
            total_price=Decimal("50.00"),
            status="confirmed",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_bookings_total_matches"


def test_booking_cancelled_at_status_consistency_enforced(db_session: Session) -> None:
    """Verify status and cancelled_at consistency via ck_bookings_cancelled_at_consistent.

    Covers: TC-DB-006, INV-5, SRS §15.3.
    """
    user = _insert_user(db_session)
    event = _insert_event(db_session)
    now = datetime(2030, 1, 1, 12, 0, tzinfo=UTC)

    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=1,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("25.00"),
            status="confirmed",
            cancelled_at=now + timedelta(minutes=5),
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_bookings_cancelled_at_consistent"
    db_session.rollback()

    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=1,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("25.00"),
            status="cancelled",
            cancelled_at=None,
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "ck_bookings_cancelled_at_consistent"


def test_booking_rejects_nonexistent_user_and_event(db_session: Session) -> None:
    """Verify foreign keys reject bookings for missing user_id or event_id.

    Covers: SRS §15.3.
    """
    event = _insert_event(db_session)
    db_session.add(
        Booking(
            user_id=999999,
            event_id=event.id,
            tickets=1,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("25.00"),
            status="confirmed",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "fk_bookings_user_id_users"
    db_session.rollback()

    user = _insert_user(db_session)
    db_session.add(
        Booking(
            user_id=user.id,
            event_id=999999,
            tickets=1,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("25.00"),
            status="confirmed",
        )
    )
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "fk_bookings_event_id_events"


def test_delete_referenced_user_or_event_restricted(db_session: Session) -> None:
    """Verify ON DELETE RESTRICT blocks deleting a user or event with bookings.

    Covers: TC-DB-007, BR-EVT-08, INV-4, SRS §15.3, §15.4.
    """
    user = _insert_user(db_session)
    event = _insert_event(db_session)
    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=2,
            ticket_price_at_booking=Decimal("25.00"),
            total_price=Decimal("50.00"),
            status="confirmed",
        )
    )
    db_session.commit()

    db_session.delete(event)
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "fk_bookings_event_id_events"
    db_session.rollback()

    db_session.delete(user)
    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()
    assert _constraint_name(exc_info.value) == "fk_bookings_user_id_users"
