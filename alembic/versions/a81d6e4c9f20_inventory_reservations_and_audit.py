"""Add stock reservations and idempotent inventory movement references.

Revision ID: a81d6e4c9f20
Revises: 9c4e7a1b2d60
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a81d6e4c9f20"
down_revision: Union[str, Sequence[str], None] = "9c4e7a1b2d60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    duplicate = bind.execute(
        sa.text(
            """
            SELECT inventory_id, reference_code, COUNT(*) AS row_count
            FROM inventory_movements
            WHERE reference_code IS NOT NULL
            GROUP BY inventory_id, reference_code
            HAVING COUNT(*) > 1
            LIMIT 1
            """
        )
    ).mappings().first()
    if duplicate:
        raise RuntimeError(
            "Cannot add inventory movement idempotency constraint: duplicate "
            f"reference_code {duplicate['reference_code']!r} exists for "
            f"inventory_id {duplicate['inventory_id']}. Resolve duplicates explicitly."
        )

    op.create_unique_constraint(
        "uq_inventory_movements_inventory_reference",
        "inventory_movements",
        ["inventory_id", "reference_code"],
    )
    op.create_table(
        "inventory_reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "inventory_id",
            sa.Integer(),
            sa.ForeignKey("inventories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reference_code", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("quantity > 0", name="ck_inventory_reservations_quantity_positive"),
        sa.CheckConstraint(
            "status IN ('active', 'released', 'fulfilled')",
            name="ck_inventory_reservations_status_valid",
        ),
        sa.UniqueConstraint(
            "inventory_id", "reference_code",
            name="uq_inventory_reservations_inventory_reference",
        ),
    )
    op.create_index(
        "ix_inventory_reservations_inventory_id",
        "inventory_reservations",
        ["inventory_id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    count = bind.execute(sa.text("SELECT COUNT(*) FROM inventory_reservations")).scalar_one()
    if count:
        raise RuntimeError(
            "Cannot downgrade while inventory reservations exist; export reservation history first."
        )
    op.drop_index("ix_inventory_reservations_inventory_id", table_name="inventory_reservations")
    op.drop_table("inventory_reservations")
    op.drop_constraint(
        "uq_inventory_movements_inventory_reference",
        "inventory_movements",
        type_="unique",
    )
