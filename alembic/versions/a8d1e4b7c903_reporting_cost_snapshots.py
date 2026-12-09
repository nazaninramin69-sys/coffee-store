"""Optional catalog costs, immutable order-item cost snapshots, reporting indexes.

Revision ID: a8d1e4b7c903
Revises: f7c9e1a4b632
"""
from alembic import op
import sqlalchemy as sa

revision = "a8d1e4b7c903"
down_revision = "f7c9e1a4b632"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("product_variants", sa.Column("unit_cost_toman", sa.BigInteger(), nullable=True))
    op.add_column("order_items", sa.Column("unit_cost_toman", sa.BigInteger(), nullable=True))
    op.create_check_constraint("ck_product_variants_unit_cost_nonnegative", "product_variants", "unit_cost_toman IS NULL OR unit_cost_toman >= 0")
    op.create_check_constraint("ck_order_items_unit_cost_nonnegative", "order_items", "unit_cost_toman IS NULL OR unit_cost_toman >= 0")
    op.create_index("ix_orders_created_at", "orders", ["created_at"])
    op.create_index("ix_refunds_created_at", "refunds", ["created_at"])


def downgrade():
    op.drop_index("ix_refunds_created_at", table_name="refunds")
    op.drop_index("ix_orders_created_at", table_name="orders")
    op.drop_constraint("ck_order_items_unit_cost_nonnegative", "order_items", type_="check")
    op.drop_constraint("ck_product_variants_unit_cost_nonnegative", "product_variants", type_="check")
    op.drop_column("order_items", "unit_cost_toman")
    op.drop_column("product_variants", "unit_cost_toman")
