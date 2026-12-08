"""Introduce product variants, warehouse inventory, and integer Toman amounts.

Revision ID: 9c4e7a1b2d60
Revises: 2b7d428de38e
"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "9c4e7a1b2d60"
down_revision: Union[str, Sequence[str], None] = "2b7d428de38e"
branch_labels = None
depends_on = None


def _assert_legacy_commerce_tables_empty() -> None:
    """Do not guess the old Numeric currency unit or invent variant mappings."""
    if context.is_offline_mode():
        # Offline SQL generation cannot inspect live row counts. The guard runs
        # when this migration is actually applied online.
        return
    bind = op.get_bind()
    tables = ("products", "order_items", "orders", "payments", "coupons")
    non_empty = []
    for table in tables:
        count = bind.execute(sa.text(f'SELECT COUNT(*) FROM "{table}"')).scalar_one()
        if count:
            non_empty.append(f"{table}={count}")
    if non_empty:
        raise RuntimeError(
            "V1 migration stopped because legacy commerce data exists ("
            + ", ".join(non_empty)
            + "). The old Numeric currency unit is not documented. Export and map this data "
              "explicitly before applying this migration; do not delete the guard."
        )


def upgrade() -> None:
    _assert_legacy_commerce_tables_empty()

    # Sellable variants are separate from bean identity.
    op.create_table(
        "product_variants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("weight_grams", sa.Integer(), nullable=False),
        sa.Column("grind_type", sa.String(length=30), nullable=False),
        sa.Column("price_toman", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("weight_grams > 0", name="ck_product_variants_weight_positive"),
        sa.CheckConstraint("price_toman > 0", name="ck_product_variants_price_positive"),
        sa.CheckConstraint(
            "grind_type IN ('whole_bean', 'espresso', 'moka_pot', 'filter', 'french_press', 'cold_brew', 'turkish', 'other')",
            name="ck_product_variants_grind_type_valid",
        ),
        sa.CheckConstraint("length(trim(sku)) > 0", name="ck_product_variants_sku_not_empty"),
        sa.UniqueConstraint("product_id", "weight_grams", "grind_type", name="uq_product_variant_configuration"),
    )
    op.create_index("ix_product_variants_product_id", "product_variants", ["product_id"])
    op.create_index("uq_product_variants_sku_lower", "product_variants", [sa.text("lower(sku)")], unique=True)

    op.create_table(
        "warehouses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=32), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("length(trim(code)) > 0", name="ck_warehouses_code_not_empty"),
    )
    op.create_table(
        "inventories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("warehouse_id", sa.Integer(), sa.ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("variant_id", sa.Integer(), sa.ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("on_hand", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reserved", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("warehouse_id", "variant_id", name="uq_inventory_warehouse_variant"),
        sa.CheckConstraint("on_hand >= 0", name="ck_inventory_on_hand_nonnegative"),
        sa.CheckConstraint("reserved >= 0", name="ck_inventory_reserved_nonnegative"),
        sa.CheckConstraint("reserved <= on_hand", name="ck_inventory_reserved_lte_on_hand"),
    )
    op.create_index("ix_inventories_variant_id", "inventories", ["variant_id"])
    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("inventory_id", sa.Integer(), sa.ForeignKey("inventories.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("movement_type", sa.String(length=20), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("reference_code", sa.String(length=100), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantity_delta <> 0", name="ck_inventory_movements_nonzero_delta"),
        sa.CheckConstraint("movement_type IN ('receipt', 'adjustment', 'sale', 'return')", name="ck_inventory_movements_type_valid"),
    )
    op.create_index("ix_inventory_movements_inventory_id", "inventory_movements", ["inventory_id"])
    op.execute(sa.text("INSERT INTO warehouses (code, name) VALUES ('MAIN', 'Main Warehouse')"))

    # Order lines now reference the exact sellable variant and keep immutable snapshots.
    op.drop_constraint("fk_order_items_product_id_products", "order_items", type_="foreignkey")
    op.drop_index("ix_order_items_product_id", table_name="order_items")
    op.add_column("order_items", sa.Column("variant_id", sa.Integer(), nullable=False))
    op.add_column("order_items", sa.Column("variant_sku", sa.String(length=64), nullable=False))
    op.add_column("order_items", sa.Column("variant_grind_type", sa.String(length=30), nullable=False))
    op.create_foreign_key("fk_order_items_variant_id_product_variants", "order_items", "product_variants", ["variant_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_order_items_variant_id", "order_items", ["variant_id"])
    op.drop_column("order_items", "product_id")
    op.create_check_constraint("ck_order_items_variant_sku_not_empty", "order_items", "length(trim(variant_sku)) > 0")

    # Remove product-level sellable attributes; these now belong to variants.
    for name in ("ck_products_price_positive", "ck_products_stock_nonnegative", "ck_products_weight_positive"):
        op.drop_constraint(name, "products", type_="check")
    for column in ("weight_grams", "price", "stock"):
        op.drop_column("products", column)

    # All stored money is integer Toman. Existing financial tables must be empty
    # because the legacy Numeric unit has no documented currency metadata.
    renamed_money_columns = (
        ("orders", "subtotal", "subtotal_toman"),
        ("orders", "discount_amount", "discount_amount_toman"),
        ("orders", "shipping_cost", "shipping_cost_toman"),
        ("orders", "total", "total_toman"),
        ("order_items", "unit_price", "unit_price_toman"),
        ("order_items", "total_price", "total_price_toman"),
        ("payments", "amount", "amount_toman"),
        ("coupons", "minimum_order_amount", "minimum_order_amount_toman"),
    )
    for table, old, new in renamed_money_columns:
        op.alter_column(table, old, new_column_name=new, existing_type=sa.Numeric(12, 2))
        op.alter_column(table, new, existing_type=sa.Numeric(12, 2), type_=sa.BigInteger(), postgresql_using=f"ROUND({new})::BIGINT")

    # Coupon percentage values use basis points: 1500 means 15.00%.
    op.drop_constraint("ck_coupons_percentage_max_100", "coupons", type_="check")
    op.alter_column("coupons", "discount_value", existing_type=sa.Numeric(12, 2), type_=sa.BigInteger(), postgresql_using="ROUND(discount_value * 100)::BIGINT")
    op.create_check_constraint("ck_coupons_percentage_max_100", "coupons", "discount_type != 'percentage' OR discount_value <= 10000")


def downgrade() -> None:
    # Downgrade is safe only while no V1 variants, inventory, or order items exist.
    bind = op.get_bind()
    protected_tables = (
        "inventory_movements", "inventories", "product_variants", "products",
        "order_items", "orders", "payments", "coupons",
    )
    for table in protected_tables:
        count = bind.execute(sa.text(f'SELECT COUNT(*) FROM "{table}"')).scalar_one()
        if count:
            raise RuntimeError(f"Cannot downgrade: {table} contains rows. Export data before downgrade.")
    extra_warehouses = bind.execute(
        sa.text("SELECT COUNT(*) FROM warehouses WHERE code <> 'MAIN'")
    ).scalar_one()
    if extra_warehouses:
        raise RuntimeError("Cannot downgrade: additional warehouses exist. Export data before downgrade.")

    op.drop_constraint("ck_coupons_percentage_max_100", "coupons", type_="check")
    op.alter_column("coupons", "discount_value", existing_type=sa.BigInteger(), type_=sa.Numeric(12, 2), postgresql_using="discount_value / 100.0")
    op.create_check_constraint("ck_coupons_percentage_max_100", "coupons", "discount_type != 'percentage' OR discount_value <= 100")
    for table, new, old in (
        ("coupons", "minimum_order_amount_toman", "minimum_order_amount"),
        ("payments", "amount_toman", "amount"),
        ("order_items", "total_price_toman", "total_price"),
        ("order_items", "unit_price_toman", "unit_price"),
        ("orders", "total_toman", "total"),
        ("orders", "shipping_cost_toman", "shipping_cost"),
        ("orders", "discount_amount_toman", "discount_amount"),
        ("orders", "subtotal_toman", "subtotal"),
    ):
        op.alter_column(table, new, new_column_name=old, existing_type=sa.BigInteger(), type_=sa.Numeric(12, 2), postgresql_using=f"{new}::NUMERIC(12,2)")

    op.drop_constraint("ck_order_items_variant_sku_not_empty", "order_items", type_="check")
    op.drop_index("ix_order_items_variant_id", table_name="order_items")
    op.drop_constraint("fk_order_items_variant_id_product_variants", "order_items", type_="foreignkey")
    op.drop_column("order_items", "variant_grind_type")
    op.drop_column("order_items", "variant_sku")
    op.drop_column("order_items", "variant_id")
    op.add_column("order_items", sa.Column("product_id", sa.Integer(), nullable=False))
    op.create_foreign_key("fk_order_items_product_id_products", "order_items", "products", ["product_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_order_items_product_id", "order_items", ["product_id"])

    op.add_column("products", sa.Column("stock", sa.Integer(), server_default="0", nullable=False))
    op.add_column("products", sa.Column("price", sa.Numeric(12, 2), nullable=False))
    op.add_column("products", sa.Column("weight_grams", sa.Integer(), nullable=False))
    op.create_check_constraint("ck_products_weight_positive", "products", "weight_grams > 0")
    op.create_check_constraint("ck_products_stock_nonnegative", "products", "stock >= 0")
    op.create_check_constraint("ck_products_price_positive", "products", "price > 0")

    op.drop_index("ix_inventory_movements_inventory_id", table_name="inventory_movements")
    op.drop_table("inventory_movements")
    op.drop_index("ix_inventories_variant_id", table_name="inventories")
    op.drop_table("inventories")
    op.drop_table("warehouses")
    op.drop_index("uq_product_variants_sku_lower", table_name="product_variants")
    op.drop_index("ix_product_variants_product_id", table_name="product_variants")
    op.drop_table("product_variants")
