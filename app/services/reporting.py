"""Read-only business reporting. Sales are cohorts by order creation, not cash flow."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import Numeric, case, cast, func, select
from sqlalchemy.orm import Session

from app.models import Coupon, Inventory, Order, OrderItem, Product, ProductVariant, Refund, User, Warehouse

RETAINED = ("paid", "processing", "shipped", "delivered")
STATUSES = ("pending", *RETAINED, "cancelled", "refunded")


def row_dict(row):
    return {key: int(value) if isinstance(value, Decimal) else value for key, value in row._mapping.items()}


class ReportingService:
    def __init__(self, db: Session, start: date, end: date):
        self.db = db
        self.start, self.end = start, end
        self.lower = datetime.combine(start, time.min, timezone.utc)
        self.upper = datetime.combine(end + timedelta(days=1), time.min, timezone.utc)
        self.pg = db.get_bind().dialect.name == "postgresql"

    def bounds(self, col):
        return (col >= self.lower, col < self.upper)

    def product_amount(self, amount, quantity):
        # PostgreSQL bigint multiplication may overflow even though SUM(bigint) is numeric.
        return (cast(amount, Numeric()) if self.pg else amount) * quantity

    def retained_orders(self):
        return Order.status.in_(RETAINED)

    def _sum(self, column):
        return func.coalesce(func.sum(column), 0)

    def _sales_columns(self):
        retained = self.retained_orders()
        return [func.count(Order.id).label("orders_created"),
                *[self._sum(case((Order.status == status, 1), else_=0)).label(f"{status}_orders") for status in STATUSES],
                self._sum(case((retained, 1), else_=0)).label("retained_orders"),
                self._sum(case((retained, Order.subtotal_toman), else_=0)).label("merchandise_subtotal_toman"),
                self._sum(case((retained, Order.discount_amount_toman), else_=0)).label("discount_toman"),
                self._sum(case((retained, Order.shipping_cost_toman), else_=0)).label("shipping_charged_toman"),
                self._sum(case((retained, Order.total_toman), else_=0)).label("retained_order_total_toman"),
                self._sum(case((Order.status == "refunded", Order.total_toman), else_=0)).label("refunded_order_total_toman")]

    def sales(self):
        data = row_dict(self.db.execute(select(*self._sales_columns()).where(*self.bounds(Order.created_at))).one())
        data["net_merchandise_sales_toman"] = data["merchandise_subtotal_toman"] - data["discount_toman"]
        return data

    def series(self, group_by):
        formats = {"day": ("YYYY-MM-DD", "%Y-%m-%d"), "month": ("YYYY-MM", "%Y-%m"), "year": ("YYYY", "%Y")}
        pg_format, sqlite_format = formats[group_by]
        period = (func.to_char(func.timezone("UTC", Order.created_at), pg_format) if self.pg
                  else func.strftime(sqlite_format, Order.created_at)).label("period")
        stmt = select(period, *self._sales_columns()).where(*self.bounds(Order.created_at)).group_by(period).order_by(period)
        rows = [row_dict(r) for r in self.db.execute(stmt)]
        for row in rows:
            row["net_merchandise_sales_toman"] = row["merchandise_subtotal_toman"] - row["discount_toman"]
        return rows

    def margin(self, sales):
        unknown = OrderItem.unit_cost_toman.is_(None)
        stmt = select(func.count(OrderItem.id), self._sum(OrderItem.quantity),
                      self._sum(case((unknown, OrderItem.quantity), else_=0)),
                      self._sum(self.product_amount(OrderItem.unit_cost_toman, OrderItem.quantity)))\
            .select_from(OrderItem).join(Order, Order.id == OrderItem.order_id)\
            .where(*self.bounds(Order.created_at), self.retained_orders())
        lines, units, unknown_units, known_cost = map(int, self.db.execute(stmt).one())
        # Also refuse a complete margin when legacy orders have missing item snapshots or inconsistent subtotals.
        per_order = select(OrderItem.order_id.label("oid"), func.sum(OrderItem.total_price_toman).label("subtotal"))\
            .group_by(OrderItem.order_id).subquery()
        incomplete = self.db.scalar(select(func.count(Order.id)).outerjoin(per_order, per_order.c.oid == Order.id)
            .where(*self.bounds(Order.created_at), self.retained_orders(),
                   (per_order.c.oid.is_(None)) | (per_order.c.subtotal != Order.subtotal_toman)))
        complete = unknown_units == 0 and incomplete == 0
        return {"order_item_lines": lines, "units_sold": units, "units_missing_cost": unknown_units,
                "orders_missing_or_inconsistent_items": incomplete,
                "known_cost_toman": known_cost, "cost_complete": complete,
                "merchandise_cost_toman": known_cost if complete else None,
                "estimated_merchandise_margin_toman": sales["net_merchandise_sales_toman"] - known_cost if complete else None}

    def customers(self):
        buyers = select(Order.user_id.label("uid"), func.count(Order.id).label("n"))\
            .where(*self.bounds(Order.created_at), self.retained_orders()).group_by(Order.user_id).subquery()
        total, repeat = self.db.execute(select(func.count(), self._sum(case((buyers.c.n > 1, 1), else_=0))).select_from(buyers)).one()
        registered, active = self.db.execute(select(func.count(User.id), self._sum(case((User.is_active.is_(True), 1), else_=0)))\
            .where(User.is_admin.is_(False))).one()
        return {"registered_non_admin_users_current": int(registered), "active_non_admin_users_current": int(active),
                "distinct_buyers_in_period": int(total), "repeat_buyers_in_period": int(repeat)}

    def customer_rows(self, offset, limit):
        stmt = select(Order.user_id.label("user_id"), func.count(Order.id).label("retained_orders"),
                      self._sum(Order.total_toman).label("retained_order_total_toman"))\
            .where(*self.bounds(Order.created_at), self.retained_orders()).group_by(Order.user_id)\
            .order_by(func.sum(Order.total_toman).desc(), Order.user_id).offset(offset).limit(limit)
        return [row_dict(row) for row in self.db.execute(stmt)]

    def products(self, offset, limit, sort):
        # Aggregate before joining the catalog so unsold products also appear exactly once.
        sold = select(ProductVariant.product_id.label("pid"), func.sum(OrderItem.quantity).label("units"),
                      func.sum(OrderItem.total_price_toman).label("sales"))\
            .select_from(OrderItem).join(Order, Order.id == OrderItem.order_id)\
            .join(ProductVariant, ProductVariant.id == OrderItem.variant_id)\
            .where(*self.bounds(Order.created_at), self.retained_orders()).group_by(ProductVariant.product_id).subquery()
        units = func.coalesce(sold.c.units, 0).label("units_sold")
        stmt = select(Product.id.label("product_id"), Product.name.label("current_product_name"), Product.is_active,
                      units, func.coalesce(sold.c.sales, 0).label("merchandise_before_discount_toman"))\
            .outerjoin(sold, sold.c.pid == Product.id).order_by(units.desc() if sort == "best" else units.asc(), Product.id)\
            .offset(offset).limit(limit)
        return [row_dict(r) for r in self.db.execute(stmt)]

    def inventory_summary(self):
        unknown = ProductVariant.unit_cost_toman.is_(None)
        stmt = select(self._sum(Inventory.on_hand).label("on_hand_units"), self._sum(Inventory.reserved).label("reserved_units"),
                      self._sum(Inventory.on_hand - Inventory.reserved).label("available_units"),
                      self._sum(self.product_amount(ProductVariant.price_toman, Inventory.on_hand)).label("retail_value_toman"),
                      self._sum(self.product_amount(ProductVariant.unit_cost_toman, Inventory.on_hand)).label("known_current_cost_value_toman"),
                      self._sum(case((unknown, Inventory.on_hand), else_=0)).label("units_missing_cost"))\
            .select_from(Inventory).join(ProductVariant, ProductVariant.id == Inventory.variant_id)
        result = row_dict(self.db.execute(stmt).one())
        result["current_cost_value_toman"] = None if result["units_missing_cost"] else result["known_current_cost_value_toman"]
        return result

    def inventory_rows(self, offset, limit, low_stock):
        available = (Inventory.on_hand - Inventory.reserved).label("available_units")
        stmt = select(Warehouse.code.label("warehouse_code"), ProductVariant.id.label("variant_id"), ProductVariant.sku,
                      Product.name.label("current_product_name"), Inventory.on_hand, Inventory.reserved, available,
                      ProductVariant.price_toman, ProductVariant.unit_cost_toman,
                      self.product_amount(ProductVariant.price_toman, Inventory.on_hand).label("retail_value_toman"),
                      case((Inventory.on_hand == 0, 0), else_=self.product_amount(ProductVariant.unit_cost_toman, Inventory.on_hand)).label("current_cost_value_toman"))\
            .select_from(Inventory).join(Warehouse, Warehouse.id == Inventory.warehouse_id)\
            .join(ProductVariant, ProductVariant.id == Inventory.variant_id).join(Product, Product.id == ProductVariant.product_id)
        if low_stock is not None:
            stmt = stmt.where(available <= low_stock)
        return [row_dict(r) for r in self.db.execute(stmt.order_by(available, Inventory.id).offset(offset).limit(limit))]

    def coupons(self, offset, limit):
        # Snapshot code survives a later rename; fallback is for legacy orders without a snapshot.
        code = func.coalesce(Order.coupon_code_snapshot, Coupon.code, "[unknown]").label("coupon_code")
        stmt = select(code, func.count(Order.id).label("retained_orders"),
                      self._sum(Order.discount_amount_toman).label("discount_toman"))\
            .select_from(Order).outerjoin(Coupon, Coupon.id == Order.coupon_id)\
            .where(*self.bounds(Order.created_at), self.retained_orders(),
                   (Order.coupon_code_snapshot.is_not(None)) | (Order.coupon_id.is_not(None)))\
            .group_by(code).order_by(func.count(Order.id).desc(), code).offset(offset).limit(limit)
        return [row_dict(r) for r in self.db.execute(stmt)]

    def refunds(self, offset=None, limit=None):
        if offset is None:
            return row_dict(self.db.execute(select(func.count(Refund.id).label("refund_count"),
                self._sum(Refund.amount_toman).label("refund_amount_toman")).where(*self.bounds(Refund.created_at))).one())
        stmt = select(Refund.id.label("refund_id"), Refund.order_id, Refund.amount_toman, Refund.created_at)\
            .where(*self.bounds(Refund.created_at)).order_by(Refund.created_at.desc(), Refund.id.desc()).offset(offset).limit(limit)
        rows = [row_dict(r) for r in self.db.execute(stmt)]
        for row in rows:
            dt = row["created_at"]
            row["created_at"] = (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)).isoformat()
        return rows

    def dashboard(self):
        sales = self.sales()
        return {"sales": sales, "margin": self.margin(sales), "customers": self.customers(),
                "inventory_current": self.inventory_summary(), "refund_events": self.refunds()}
