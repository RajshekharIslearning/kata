"""Initial schema for users, events, and bookings.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12 01:25:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create users, events, and bookings tables with all SRS §15 constraints."""
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=10), server_default="user", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("email = lower(email)", name="email_lowercase"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        sa.CheckConstraint("role IN ('user','admin')", name="role"),
    )

    op.create_table(
        "events",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("event_code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("venue", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ticket_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("seats_available", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_events"),
        sa.UniqueConstraint("event_code", name="uq_events_event_code"),
        sa.CheckConstraint(
            "event_code ~ '^[A-Z0-9][A-Z0-9_-]{2,29}$'",
            name="code_format",
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        sa.CheckConstraint("length(btrim(venue)) > 0", name="venue_not_blank"),
        sa.CheckConstraint(
            "category IN ('concert','conference','sports','theatre','other')",
            name="category",
        ),
        sa.CheckConstraint(
            "ticket_price >= 0 AND ticket_price <= 1000000",
            name="price_range",
        ),
        sa.CheckConstraint(
            "capacity BETWEEN 1 AND 1000000",
            name="capacity_range",
        ),
        sa.CheckConstraint("seats_available >= 0", name="seats_nonneg"),
        sa.CheckConstraint(
            "seats_available <= capacity",
            name="seats_le_capacity",
        ),
    )
    op.create_index("ix_events_starts_at", "events", ["starts_at"], unique=False)

    op.create_table(
        "bookings",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("event_id", sa.BigInteger(), nullable=False),
        sa.Column("tickets", sa.Integer(), nullable=False),
        sa.Column(
            "ticket_price_at_booking",
            sa.Numeric(precision=10, scale=2),
            nullable=False,
        ),
        sa.Column("total_price", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column(
            "status",
            sa.String(length=10),
            server_default="confirmed",
            nullable=False,
        ),
        sa.Column(
            "booked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_bookings_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["events.id"],
            name="fk_bookings_event_id_events",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("tickets >= 1", name="tickets_positive"),
        sa.CheckConstraint(
            "ticket_price_at_booking >= 0",
            name="unit_price_nonneg",
        ),
        sa.CheckConstraint(
            "total_price = ticket_price_at_booking * tickets",
            name="total_matches",
        ),
        sa.CheckConstraint(
            "status IN ('confirmed','cancelled')",
            name="status",
        ),
        sa.CheckConstraint(
            "(status = 'cancelled') = (cancelled_at IS NOT NULL)",
            name="cancelled_at_consistent",
        ),
    )
    op.create_index(
        "ix_bookings_user_id_booked_at",
        "bookings",
        ["user_id", sa.text("booked_at DESC")],
        unique=False,
    )
    op.create_index("ix_bookings_event_id", "bookings", ["event_id"], unique=False)


def downgrade() -> None:
    """Drop bookings, events, and users tables in reverse dependency order."""
    op.drop_index("ix_bookings_event_id", table_name="bookings")
    op.drop_index("ix_bookings_user_id_booked_at", table_name="bookings")
    op.drop_table("bookings")

    op.drop_index("ix_events_starts_at", table_name="events")
    op.drop_table("events")

    op.drop_table("users")
