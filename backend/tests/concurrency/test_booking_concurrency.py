"""Concurrency tests for booking, add-seats, and delete races (TC-CONC-001..004, 007..009)."""

import asyncio
import threading
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal

import httpx
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.bookings.models import Booking
from app.bookings.repository import reserve_seats_atomic
from app.bookings.service import book_event_tickets
from app.core.clock import FixedClock, get_clock
from app.core.config import Settings
from app.core.database import get_session
from app.core.errors import EventHasBookings, EventNotFound, InsufficientSeats
from app.core.security import create_access_token, hash_password
from app.events.models import Event
from app.events.schemas import AddSeatsRequest
from app.events.service import add_event_seats, delete_existing_event
from app.main import create_app
from app.users.models import User


def _assert_invariants(session: Session, event_id: int) -> tuple[int, int]:
    """Assert INV-1 (0 <= seats <= capacity) and INV-2 (capacity == seats + confirmed)."""
    session.expire_all()
    event = session.get(Event, event_id)
    assert event is not None
    confirmed_sum = session.execute(
        select(func.coalesce(func.sum(Booking.tickets), 0)).where(
            Booking.event_id == event_id, Booking.status == "confirmed"
        )
    ).scalar_one()
    assert 0 <= event.seats_available <= event.capacity
    assert event.capacity == event.seats_available + confirmed_sum
    return event.capacity, event.seats_available


def _seed_users_and_event(
    db_session: Session,
    *,
    user_count: int,
    capacity: int,
    seats_available: int | None = None,
) -> tuple[list[User], Event]:
    """Insert test users and an upcoming event into PostgreSQL."""
    users = [
        User(
            name=f"User {i}",
            email=f"conc_user_{i}@example.com",
            password_hash=hash_password("SecurePass123"),
            role="user",
        )
        for i in range(user_count)
    ]
    db_session.add_all(users)
    event = Event(
        event_code="CONC-101",
        name="Concurrency Event",
        venue="Main Hall",
        category="conference",
        starts_at=datetime(2030, 6, 15, 10, 0, 0, tzinfo=UTC),
        ticket_price=Decimal("100.00"),
        capacity=capacity,
        seats_available=capacity if seats_available is None else seats_available,
    )
    db_session.add(event)
    db_session.commit()
    for user in users:
        db_session.refresh(user)
    db_session.refresh(event)
    return users, event


def test_concurrent_7_vs_5_on_10_seats_never_oversells(
    db_session: Session, test_database_url: str
) -> None:
    """Verify simultaneous 7-ticket and 5-ticket requests on 10 seats allow only one winner.

    Covers: FR-BOOK-008, NFR-INT-01, INV-1, INV-2, TC-CONC-001.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    engine = create_engine(test_database_url, pool_size=5, max_overflow=5)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        for iteration in range(3):
            with engine.begin() as conn:
                conn.exec_driver_sql(
                    "TRUNCATE TABLE bookings, events, users RESTART IDENTITY CASCADE"
                )
            with session_factory() as setup_session:
                users, event = _seed_users_and_event(
                    setup_session, user_count=2, capacity=10
                )

            barrier = threading.Barrier(2)

            def _worker(
                user_id: int,
                tickets: int,
                *,
                sync_barrier: threading.Barrier = barrier,
                target_event_id: int = event.id,
            ) -> str:
                with session_factory() as worker_session:
                    sync_barrier.wait(timeout=5)
                    try:
                        book_event_tickets(
                            worker_session,
                            user_id=user_id,
                            event_id=target_event_id,
                            tickets=tickets,
                            clock=clock,
                        )
                        return "ok"
                    except InsufficientSeats:
                        return "insufficient"

            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(_worker, users[0].id, 7)
                f2 = pool.submit(_worker, users[1].id, 5)
                outcomes = sorted([f1.result(timeout=10), f2.result(timeout=10)])

            assert outcomes == ["insufficient", "ok"], f"iteration={iteration}"
            with session_factory() as check_session:
                _, seats = _assert_invariants(check_session, event.id)
                assert seats in {3, 5}
    finally:
        engine.dispose()


def test_deterministic_interleave_blocks_until_first_commits(
    db_session: Session, test_database_url: str
) -> None:
    """Verify session B blocks on row lock while A holds uncommitted reservation, then fails.

    Covers: FR-BOOK-008, NFR-INT-01, SRS §12.5.2, TC-CONC-002.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    users, event = _seed_users_and_event(db_session, user_count=2, capacity=10)
    engine = create_engine(test_database_url, pool_size=4, max_overflow=2)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    b_started = threading.Event()

    try:
        with session_factory() as session_a:
            reserved = reserve_seats_atomic(
                session_a, event_id=event.id, tickets=7, now=clock.now()
            )
            assert reserved is not None

            def _worker_b() -> str:
                with session_factory() as session_b:
                    b_started.set()
                    try:
                        book_event_tickets(
                            session_b,
                            user_id=users[1].id,
                            event_id=event.id,
                            tickets=5,
                            clock=clock,
                        )
                        return "ok"
                    except InsufficientSeats:
                        return "insufficient"

            with ThreadPoolExecutor(max_workers=1) as pool:
                future_b = pool.submit(_worker_b)
                assert b_started.wait(timeout=5)
                # Give thread B a moment to reach PostgreSQL's row lock, then verify it is blocked.
                threading.Event().wait(0.15)
                assert not future_b.done()
                session_a.commit()
                assert future_b.result(timeout=10) == "insufficient"

        with session_factory() as check_session:
            db_event = check_session.get(Event, event.id)
            assert db_event is not None
            assert db_event.seats_available == 3
    finally:
        engine.dispose()


def test_40_concurrent_single_ticket_bookings_on_20_seats(
    db_session: Session, test_database_url: str
) -> None:
    """Verify 40 concurrent 1-ticket requests on 20 seats yield 20 successes and 0 seats left.

    Covers: FR-BOOK-008, NFR-INT-01, INV-1, INV-2, TC-CONC-003.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    users, event = _seed_users_and_event(db_session, user_count=40, capacity=20)
    engine = create_engine(test_database_url, pool_size=40, max_overflow=10)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = threading.Barrier(40)

    def _worker(user_id: int) -> str:
        with session_factory() as worker_session:
            barrier.wait(timeout=10)
            try:
                book_event_tickets(
                    worker_session,
                    user_id=user_id,
                    event_id=event.id,
                    tickets=1,
                    clock=clock,
                )
                return "ok"
            except InsufficientSeats:
                return "insufficient"

    try:
        with ThreadPoolExecutor(max_workers=40) as pool:
            futures = [pool.submit(_worker, user.id) for user in users]
            outcomes = [f.result(timeout=20) for f in futures]

        assert outcomes.count("ok") == 20
        assert outcomes.count("insufficient") == 20
        _, seats = _assert_invariants(db_session, event.id)
        assert seats == 0
    finally:
        engine.dispose()


def test_concurrent_mixed_quantities_preserve_invariants(
    db_session: Session, test_database_url: str
) -> None:
    """Verify mixed concurrent ticket quantities preserve INV-1 and INV-2.

    Covers: FR-BOOK-008, INV-1, INV-2, TC-CONC-004.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    quantities = [3, 4, 2, 5, 1, 3, 2, 4]
    users, event = _seed_users_and_event(
        db_session, user_count=len(quantities), capacity=12
    )
    engine = create_engine(test_database_url, pool_size=10, max_overflow=5)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = threading.Barrier(len(quantities))

    def _worker(user_id: int, qty: int) -> None:
        with session_factory() as worker_session:
            barrier.wait(timeout=10)
            try:
                book_event_tickets(
                    worker_session,
                    user_id=user_id,
                    event_id=event.id,
                    tickets=qty,
                    clock=clock,
                )
            except InsufficientSeats:
                pass

    try:
        with ThreadPoolExecutor(max_workers=len(quantities)) as pool:
            futures = [
                pool.submit(_worker, user.id, qty)
                for user, qty in zip(users, quantities, strict=True)
            ]
            for f in futures:
                f.result(timeout=15)

        _assert_invariants(db_session, event.id)
    finally:
        engine.dispose()


def test_concurrent_add_seats_has_no_lost_updates(
    db_session: Session, test_database_url: str
) -> None:
    """Verify N concurrent add-seats operations sum without lost updates.

    Covers: FR-ADMIN-001, INV-1, INV-2, TC-CONC-007.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    _, event = _seed_users_and_event(
        db_session, user_count=1, capacity=10, seats_available=4
    )
    engine = create_engine(test_database_url, pool_size=10, max_overflow=5)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = threading.Barrier(10)

    def _worker() -> None:
        with session_factory() as worker_session:
            barrier.wait(timeout=10)
            add_event_seats(
                worker_session,
                event.id,
                AddSeatsRequest(seats=5),
                clock=clock,
            )

    try:
        with ThreadPoolExecutor(max_workers=10) as pool:
            futures = [pool.submit(_worker) for _ in range(10)]
            for f in futures:
                f.result(timeout=15)

        db_session.expire_all()
        updated = db_session.get(Event, event.id)
        assert updated is not None
        assert updated.capacity == 60
        assert updated.seats_available == 54
    finally:
        engine.dispose()


def test_http_level_concurrent_7_vs_5_via_async_client(
    db_session: Session, test_database_url: str
) -> None:
    """Verify HTTP-level concurrent POST /book 7 vs 5 yields one 201 and one 409.

    Covers: FR-BOOK-008, INV-2, TC-CONC-008.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    users, event = _seed_users_and_event(db_session, user_count=2, capacity=10)
    engine = create_engine(test_database_url, pool_size=5, max_overflow=5)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _override_session() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    application = create_app()
    application.dependency_overrides[get_session] = _override_session
    application.dependency_overrides[get_clock] = lambda: clock

    secret = Settings().JWT_SECRET
    token_a = create_access_token(
        subject=str(users[0].id), secret=secret, now=clock.now(), expires_minutes=60
    )
    token_b = create_access_token(
        subject=str(users[1].id), secret=secret, now=clock.now(), expires_minutes=60
    )

    async def _run() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            r1, r2 = await asyncio.gather(
                client.post(
                    f"/api/events/{event.id}/book",
                    json={"tickets": 7},
                    headers={"Authorization": f"Bearer {token_a}"},
                ),
                client.post(
                    f"/api/events/{event.id}/book",
                    json={"tickets": 5},
                    headers={"Authorization": f"Bearer {token_b}"},
                ),
            )
            return [r1, r2]

    try:
        responses = asyncio.run(_run())
        statuses = sorted(r.status_code for r in responses)
        assert statuses == [201, 409]
        _, seats = _assert_invariants(db_session, event.id)
        assert seats in {3, 5}
    finally:
        engine.dispose()


def test_delete_vs_booking_race_leaves_no_orphan(
    db_session: Session, test_database_url: str
) -> None:
    """Verify concurrent delete and booking never leave an orphaned booking.

    Covers: FR-EVENT-006, FR-BOOK-008, INV-4, TC-CONC-009.
    """
    clock = FixedClock(datetime(2030, 1, 1, 0, 0, 0, tzinfo=UTC))
    users, event = _seed_users_and_event(db_session, user_count=1, capacity=10)
    event_id = event.id
    user_id = users[0].id
    engine = create_engine(test_database_url, pool_size=4, max_overflow=2)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    barrier = threading.Barrier(2)

    def _book() -> str:
        with session_factory() as s:
            barrier.wait(timeout=5)
            try:
                book_event_tickets(
                    s, user_id=user_id, event_id=event_id, tickets=2, clock=clock
                )
                return "booked"
            except EventNotFound:
                return "not_found"

    def _delete() -> str:
        with session_factory() as s:
            barrier.wait(timeout=5)
            try:
                delete_existing_event(s, event_id)
                return "deleted"
            except EventHasBookings:
                return "has_bookings"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_book = pool.submit(_book)
            f_del = pool.submit(_delete)
            book_res = f_book.result(timeout=10)
            del_res = f_del.result(timeout=10)

        assert (book_res, del_res) in {
            ("booked", "has_bookings"),
            ("not_found", "deleted"),
        }
        db_session.expire_all()
        booking_count = db_session.execute(
            select(func.count(Booking.id)).where(Booking.event_id == event_id)
        ).scalar_one()
        persisted_event = db_session.get(Event, event_id)
        if del_res == "deleted":
            assert persisted_event is None
            assert booking_count == 0
        else:
            assert persisted_event is not None
            assert booking_count == 1
    finally:
        engine.dispose()
