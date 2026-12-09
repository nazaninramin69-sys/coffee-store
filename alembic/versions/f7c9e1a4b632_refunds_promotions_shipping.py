"""Refund audit, coupon limits and shipping methods.

Revision ID: f7c9e1a4b632
Revises: e6b8d0f3a521
"""
from alembic import op
import sqlalchemy as sa

revision = "f7c9e1a4b632"
down_revision = "e6b8d0f3a521"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("coupons", sa.Column("per_user_limit", sa.Integer(), nullable=True))
    op.add_column("coupons", sa.Column("maximum_discount_toman", sa.BigInteger(), nullable=True))
    op.create_check_constraint("ck_coupons_per_user_limit_positive", "coupons", "per_user_limit IS NULL OR per_user_limit > 0")
    op.create_check_constraint("ck_coupons_max_discount_positive", "coupons", "maximum_discount_toman IS NULL OR maximum_discount_toman > 0")
    op.add_column("orders", sa.Column("coupon_code_snapshot", sa.String(50), nullable=True))
    op.add_column("orders", sa.Column("shipping_method_code", sa.String(40), nullable=True))
    op.add_column("orders", sa.Column("shipping_method_name", sa.String(100), nullable=True))
    op.create_table("shipping_methods",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("base_toman", sa.BigInteger(), nullable=False),
        sa.Column("per_kg_toman", sa.BigInteger(), nullable=False),
        sa.Column("free_threshold_toman", sa.BigInteger()),
        sa.Column("max_weight_grams", sa.Integer()),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint("base_toman >= 0 AND per_kg_toman >= 0", name="ck_shipping_rates_nonnegative"),
        sa.CheckConstraint("free_threshold_toman IS NULL OR free_threshold_toman >= 0", name="ck_shipping_free_threshold"),
        sa.CheckConstraint("max_weight_grams IS NULL OR max_weight_grams > 0", name="ck_shipping_max_weight"),
    )
    op.create_table("refunds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="RESTRICT"), unique=True, nullable=False),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id", ondelete="RESTRICT"), unique=True, nullable=False),
        sa.Column("admin_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("provider_reference", sa.String(150), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount_toman > 0", name="ck_refunds_amount_positive"),
    )


def downgrade():
    op.drop_table("refunds")
    op.drop_table("shipping_methods")
    for name in ("shipping_method_name", "shipping_method_code", "coupon_code_snapshot"):
        op.drop_column("orders", name)
    op.drop_constraint("ck_coupons_max_discount_positive", "coupons", type_="check")
    op.drop_constraint("ck_coupons_per_user_limit_positive", "coupons", type_="check")
    op.drop_column("coupons", "maximum_discount_toman")
    op.drop_column("coupons", "per_user_limit")
