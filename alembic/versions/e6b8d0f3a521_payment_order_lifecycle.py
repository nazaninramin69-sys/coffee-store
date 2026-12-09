"""Payment attempts and order payment deadlines.

Revision ID: e6b8d0f3a521
Revises: d5a7c9e2f410
"""
from alembic import op
import sqlalchemy as sa

revision = "e6b8d0f3a521"
down_revision = "d5a7c9e2f410"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("orders", sa.Column("payment_due_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE orders SET payment_due_at = created_at + INTERVAL '30 minutes' WHERE status = 'pending'")
    op.create_index("ix_orders_payment_due_at", "orders", ["payment_due_at"])
    op.add_column("payments", sa.Column("authority", sa.String(100), nullable=True))
    op.create_unique_constraint("uq_payments_authority", "payments", ["authority"])
    op.create_index("uq_payments_open_order", "payments", ["order_id"], unique=True,
                    postgresql_where=sa.text("status IN ('pending', 'successful')"))


def downgrade():
    op.drop_index("uq_payments_open_order", table_name="payments")
    op.drop_constraint("uq_payments_authority", "payments", type_="unique")
    op.drop_column("payments", "authority")
    op.drop_index("ix_orders_payment_due_at", table_name="orders")
    op.drop_column("orders", "payment_due_at")
