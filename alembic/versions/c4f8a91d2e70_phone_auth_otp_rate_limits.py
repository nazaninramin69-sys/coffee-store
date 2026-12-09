"""Add phone authentication, OTP sessions, and auth rate-limit buckets.

Revision ID: c4f8a91d2e70
Revises: b7c2d9e41a60
Create Date: 2026-12-09
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4f8a91d2e70"
down_revision: Union[str, Sequence[str], None] = "b7c2d9e41a60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "users",
        "email",
        existing_type=sa.String(length=255),
        nullable=True,
    )
    op.drop_constraint("ck_users_email_not_empty", "users", type_="check")
    op.create_check_constraint(
        "ck_users_email_not_empty",
        "users",
        "email IS NULL OR length(trim(email)) > 0",
    )
    op.add_column("users", sa.Column("phone", sa.String(length=20), nullable=True))
    op.add_column(
        "users",
        sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_users_phone_not_empty",
        "users",
        "phone IS NULL OR length(trim(phone)) > 0",
    )
    op.create_check_constraint(
        "ck_users_email_or_phone",
        "users",
        "email IS NOT NULL OR phone IS NOT NULL",
    )
    op.create_index("uq_users_phone", "users", ["phone"], unique=True)

    op.create_table(
        "phone_otps",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("purpose", sa.String(length=30), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('verify_phone', 'login', 'password_reset')",
            name="ck_phone_otps_purpose_valid",
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_phone_otps_attempts_nonnegative"),
    )
    op.create_index(
        "ix_phone_otps_phone_purpose_created",
        "phone_otps",
        ["phone", "purpose", "created_at"],
    )
    op.create_index("ix_phone_otps_expires_at", "phone_otps", ["expires_at"])
    op.create_index(
        "uq_phone_otps_one_pending",
        "phone_otps",
        ["phone", "purpose"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL"),
    )

    op.create_table(
        "auth_rate_limit_buckets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("subject_hash", sa.String(length=64), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.UniqueConstraint(
            "action",
            "subject_hash",
            "window_start",
            name="uq_auth_rate_limit_bucket_key",
        ),
    )


def downgrade() -> None:
    bind = op.get_bind()
    phone_only_users = bind.execute(
        sa.text("SELECT count(*) FROM users WHERE email IS NULL AND phone IS NOT NULL")
    ).scalar_one()
    if phone_only_users:
        raise RuntimeError(
            "Cannot downgrade phone authentication while phone-only users exist. "
            "Assign an email to every phone-only account first."
        )

    op.drop_table("auth_rate_limit_buckets")

    op.drop_index("uq_phone_otps_one_pending", table_name="phone_otps")
    op.drop_index("ix_phone_otps_expires_at", table_name="phone_otps")
    op.drop_index(
        "ix_phone_otps_phone_purpose_created",
        table_name="phone_otps",
    )
    op.drop_table("phone_otps")

    op.drop_index("uq_users_phone", table_name="users")
    op.drop_constraint("ck_users_email_or_phone", "users", type_="check")
    op.drop_constraint("ck_users_phone_not_empty", "users", type_="check")
    op.drop_constraint("ck_users_email_not_empty", "users", type_="check")
    op.drop_column("users", "phone_verified_at")
    op.drop_column("users", "phone")
    op.alter_column(
        "users",
        "email",
        existing_type=sa.String(length=255),
        nullable=False,
    )
    op.create_check_constraint(
        "ck_users_email_not_empty",
        "users",
        "length(trim(email)) > 0",
    )
