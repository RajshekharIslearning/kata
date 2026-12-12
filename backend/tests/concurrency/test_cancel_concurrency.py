"""Concurrency tests for booking cancellation and cancel/book races (TC-CONC-005, 006)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
import threading

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.bookings.models import Booking
from app.bookings.service import book_event_tickets, cancel_user_booking
from app.core.clock import FixedClock
from app.core.errors import BookingAlreadyCancelled, InsufficientSeats
from app.core.security import hash_password
from app.events.models import Event
from app.users.models import User


def test_two_concurrent_cancellations_restore_seats_exactly_once(
    db_session: Session, test_database_url: str
) -> None:
    """Verify two concurrent cancels of one booking allow only one success and one 409.

    Covers: FR-BOOK-006, FR-BOOK-007, INV-1, INV-2, TC-CONC-005.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    user = User(
        name="Owner",
        email="cancel_owner@example.com",
        password_hash=hash_password("SecurePass123"),
        role="user",
    )
    db_session.add(user)
    event = Event(
        event_code="CCAN-1",
        name="Concurrent Cancel Event",
        venue="Main Hall",
        category="concert",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("100.00"),
        capacity=10,
        seats_available=10,
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(event)

    booking, _ = book_event_tickets(
        db_session, user_id=user.id, event_id=event.id, tickets=4, clock=clock
    )

    engine = create_engine(test_database_url, pool_size=4, max_overflow=2)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = threading.Barrier(2)

    def _worker() -> str:
        with session_factory() as worker_session:
            barrier.wait(timeout=5)
            try:
                cancel_user_booking(
                    worker_session,
                    booking_id=booking.id,
                    user_id=user.id,
                    clock=clock,
                )
                return "cancelled"
            except BookingAlreadyCancelled:
                return "already_cancelled"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_worker)
            f2 = pool.submit(_worker)
            outcomes = sorted([f1.result(timeout=10), f2.result(timeout=10)])

        assert outcomes == ["already_cancelled", "cancelled"]

        db_session.expire_all()
        persisted_event = db_session.get(Event, event.id)
        persisted_booking = db_session.get(Booking, booking.id)
        assert persisted_event is not None
        assert persisted_booking is not None
        assert persisted_booking.status == "cancelled"
        assert persisted_event.seats_available == 10
        assert 0 <= persisted_event.seats_available <= persisted_event.capacity
    finally:
        engine.dispose()


def test_cancel_and_book_racing_on_full_event_preserves_invariants(
    db_session: Session, test_database_url: str
) -> None:
    """Verify cancel and book racing on a full event leave valid inventory and INV-2.

    Covers: FR-BOOK-006, FR-BOOK-008, INV-1, INV-2, TC-CONC-006.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
    alice = User(
        name="Alice",
        email="alice_race@example.com",
        password_hash=hash_password("SecurePass123"),
        role="user",
    )
    bob = User(
        name="Bob",
        email="bob_race@example.com",
        password_hash=hash_password("SecurePass123"),
        role="user",
    )
    db_session.add_all([alice, bob])
    event = Event(
        event_code="RACE-FULL",
        name="Full Event Race",
        venue="Arena",
        category="sports",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("50.00"),
        capacity=5,
        seats_available=5,
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(alice)
    db_session.refresh(bob)
    db_session.refresh(event)

    alice_booking, _ = book_event_tickets(
        db_session, user_id=alice.id, event_id=event.id, tickets=5, clock=clock
    )

    engine = create_engine(test_database_url, pool_size=4, max_overflow=2)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = threading.Barrier(2)

    def _cancel() -> str:
        with session_factory() as s:
            barrier.wait(timeout=5)
            cancel_user_booking(
                s, booking_id=alice_booking.id, user_id=alice.id, clock=clock
            )
            return "cancelled"

    def _book() -> str:
        with session_factory() as s:
            barrier.wait(timeout=5)
            try:
                book_event_tickets(
                    s, user_id=bob.id, event_id=event.id, tickets=3, clock=clock
                )
                return "booked"
            except InsufficientSeats:
                return "insufficient"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_cancel = pool.submit(_cancel)
            f_book = pool.submit(_book)
            cancel_res = f_cancel.result(timeout=10)
            book_res = f_book.result(timeout=10)

        assert cancel_res == "cancelled"
        assert book_res in {"booked", "insufficient"}

        db_session.expire_all()
        persisted_event = db_session.get(Event, event.id)
        assert persisted_event is not None
        confirmed_sum = db_session.execute(
            select(func.coalesce(func.sum(Booking.tickets), 0)).where(
                Booking.event_id == event.id, Booking.status == "confirmed"
            )
        ).scalar_one()
        assert 0 <= persisted_event.seats_available <= persisted_event.capacity
        assert (
            persisted_event.capacity == persisted_event.seats_available + confirmed_sum
        )
    finally:
        engine.dispose()
