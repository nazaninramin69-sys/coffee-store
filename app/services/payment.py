from collections import Counter
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.models import Coupon, Inventory, InventoryMovement, InventoryReservation, Order, Payment, Refund
from app.services.cart import CartError
from app.services.payment_gateway import get_gateway


def now():
    return datetime.now(timezone.utc)


def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class PaymentService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()

    def _order(self, order_id, user_id=None):
        stmt = select(Order).where(Order.id == order_id)
        if user_id is not None:
            stmt = stmt.where(Order.user_id == user_id)
        order = self.db.scalar(stmt.with_for_update().execution_options(populate_existing=True))
        if order is None:
            raise CartError("Order not found", 404)
        return order

    def _open(self, order):
        return self.db.scalar(select(Payment).where(Payment.order_id == order.id,
            Payment.status.in_(["pending", "successful"])).execution_options(populate_existing=True))

    def _expired(self, order):
        return order.payment_due_at is not None and aware(order.payment_due_at) <= now()

    def _pending(self, order):
        if order.status != "pending":
            raise CartError("Order is not pending", 409)
        if order.payment_due_at is None or self._expired(order):
            raise CartError("Order payment deadline has passed or is missing", 409)

    def _stock(self, order, fulfill):
        # Lock reservation rows and inventory rows in a deterministic variant order.
        rows = list(self.db.scalars(select(InventoryReservation).join(Inventory)
            .where(InventoryReservation.reference_code == order.order_number)
            .order_by(Inventory.variant_id, Inventory.id).with_for_update(of=InventoryReservation).execution_options(populate_existing=True)))
        expected = Counter()
        for item in order.items:
            expected[item.variant_id] += item.quantity
        actual = Counter()
        pairs = []
        for row in rows:
            inv = self.db.get(Inventory, row.inventory_id, with_for_update=True, populate_existing=True)
            if row.status != "active" or inv is None or inv.reserved < row.quantity or inv.on_hand < row.quantity:
                raise CartError("Order stock reservation is inconsistent", 409)
            actual[inv.variant_id] += row.quantity
            pairs.append((row, inv))
        if not expected or actual != expected:
            raise CartError("Order stock reservation does not match order items", 409)
        for row, inv in pairs:
            inv.reserved -= row.quantity
            if fulfill:
                inv.on_hand -= row.quantity
                row.status = "fulfilled"
                row.fulfilled_at = now()
                self.db.add(InventoryMovement(inventory_id=inv.id, movement_type="sale",
                    quantity_delta=-row.quantity, reference_code=order.order_number,
                    note="Order payment finalized"))
            else:
                row.status = "released"
                row.released_at = now()

    def start(self, order_id, user_id):
        try:
            order = self._order(order_id, user_id)
            if order.status == "paid":
                result = self._open(order)
                self.db.commit()
                return order, result
            self._pending(order)
            if self.settings.is_production and self.settings.payment_provider == "disabled":
                raise CartError("Payment gateway is not configured", 503)
            existing = self._open(order)
            if existing and existing.status != "pending":
                raise CartError("Payment needs reconciliation", 409)
            if order.total_toman == 0:
                if existing:
                    raise CartError("Payment needs reconciliation", 409)
                self._stock(order, True)
                order.status = "paid"
                self.db.commit()
                return order, None
            gateway = get_gateway(self.settings)
            if existing:
                if existing.payment_method != "mock" or not existing.authority or existing.amount_toman != order.total_toman:
                    raise CartError("Payment needs reconciliation", 409)
                self.db.commit()
                return order, existing
            payment = Payment(order_id=order.id, amount_toman=order.total_toman,
                payment_method="mock", status="pending", authority=gateway.create(order.id, order.total_toman))
            self.db.add(payment)
            self.db.commit()
            return order, payment
        except Exception:
            self.db.rollback()
            raise

    def _by_authority(self, authority):
        # Always acquire order lock before payment lock or update.
        order_id = self.db.scalar(select(Payment.order_id).where(Payment.authority == authority))
        if order_id is None:
            raise CartError("Payment not found", 404)
        order = self._order(order_id)
        payment = self.db.scalar(select(Payment).where(Payment.authority == authority)
            .with_for_update().execution_options(populate_existing=True))
        if payment.payment_method != "mock" or payment.amount_toman != order.total_toman:
            raise CartError("Payment needs reconciliation", 409)
        return order, payment

    def simulate(self, authority, user_id, outcome):
        try:
            gateway = get_gateway(self.settings)
            order, payment = self._by_authority(authority)
            if order.user_id != user_id:
                raise CartError("Payment not found", 404)
            self._pending(order)
            if payment.status != "pending":
                raise CartError("Payment is not pending", 409)
            result = gateway.sign(authority, payment.amount_toman, outcome)
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    def callback(self, authority, outcome, proof):
        try:
            gateway = get_gateway(self.settings)
            order, payment = self._by_authority(authority)
            if not gateway.verify(authority, payment.amount_toman, outcome, proof):
                raise CartError("Invalid gateway proof", 400)
            if payment.status == "successful" and outcome == "success":
                self.db.commit()
                return order, payment
            if payment.status == "failed" and outcome == "failure":
                self.db.commit()
                return order, payment
            self._pending(order)
            if payment.status != "pending":
                raise CartError("Payment is not pending", 409)
            if outcome == "success":
                self._stock(order, True)
                payment.status = "successful"
                payment.transaction_id = "mock:" + authority
                order.status = "paid"
            else:
                payment.status = "failed"
            self.db.commit()
            return order, payment
        except Exception:
            self.db.rollback()
            raise

    def cancel(self, order_id, user_id=None, expired_only=False):
        try:
            order = self._order(order_id, user_id)
            if order.status != "pending" or (expired_only and not self._expired(order)):
                raise CartError("Order cannot be cancelled", 409)
            payment = self._open(order)
            if payment:
                # Never auto-close a real or unknown PSP attempt without reconciliation.
                if payment.status != "pending" or payment.payment_method != "mock" or not payment.authority:
                    raise CartError("Payment needs reconciliation before cancellation", 409)
                payment.status = "failed"
            self._stock(order, False)
            if order.coupon_id is not None:
                coupon = self.db.get(Coupon, order.coupon_id, with_for_update=True, populate_existing=True)
                if coupon is not None and coupon.used_count > 0:
                    coupon.used_count -= 1
            order.status = "cancelled"
            self.db.commit()
            return order
        except Exception:
            self.db.rollback()
            raise

    def refund(self, order_id, admin_id, reason):
        try:
            order = self._order(order_id)
            existing = self.db.scalar(select(Refund).where(Refund.order_id == order.id))
            if existing is not None:
                self.db.commit()
                return existing
            if order.status not in {"paid", "processing"}:
                raise CartError("Only paid, unshipped orders can be refunded", 409)
            payment = self._open(order)
            if (payment is None or payment.status != "successful" or payment.payment_method != "mock"
                    or not payment.authority or payment.amount_toman != order.total_toman
                    or payment.transaction_id != "mock:" + payment.authority):
                raise CartError("Payment requires reconciliation; mock refund unavailable", 409)
            gateway = get_gateway(self.settings)
            rows = list(self.db.scalars(select(InventoryReservation).join(Inventory)
                .where(InventoryReservation.reference_code == order.order_number)
                .order_by(Inventory.variant_id, Inventory.id).with_for_update(of=InventoryReservation)))
            expected, actual = Counter(), Counter()
            for item in order.items:
                expected[item.variant_id] += item.quantity
            pairs = []
            for row in rows:
                inv = self.db.get(Inventory, row.inventory_id, with_for_update=True, populate_existing=True)
                if inv is None or row.status != "fulfilled":
                    raise CartError("Order fulfillment needs reconciliation", 409)
                sale = self.db.scalar(select(InventoryMovement).where(
                    InventoryMovement.inventory_id == inv.id,
                    InventoryMovement.reference_code == order.order_number,
                    InventoryMovement.movement_type == "sale"))
                if sale is None or sale.quantity_delta != -row.quantity:
                    raise CartError("Order sale audit needs reconciliation", 409)
                actual[inv.variant_id] += row.quantity
                pairs.append((row, inv))
            if not expected or actual != expected:
                raise CartError("Order stock does not match order items", 409)
            # Preserve fulfilled reservations as historical records; append compensating return movements.
            reference = "refund:" + order.order_number
            for row, inv in pairs:
                if self.db.scalar(select(InventoryMovement.id).where(
                    InventoryMovement.inventory_id == inv.id, InventoryMovement.reference_code == reference)):
                    raise CartError("Stock refund requires reconciliation", 409)
                inv.on_hand += row.quantity
                self.db.add(InventoryMovement(inventory_id=inv.id, movement_type="return",
                    quantity_delta=row.quantity, reference_code=reference, note="Full refund before shipment"))
            refund = Refund(order_id=order.id, payment_id=payment.id, admin_id=admin_id,
                            amount_toman=payment.amount_toman, reason=reason,
                            provider_reference=gateway.refund(payment.authority, payment.amount_toman))
            self.db.add(refund)
            payment.status = "refunded"
            order.status = "refunded"
            # Completed purchases retain coupon usage even when refunded (anti-abuse policy).
            self.db.commit()
            return refund
        except Exception:
            self.db.rollback()
            raise

    def get_refund(self, order_id, user_id=None):
        stmt = select(Refund).join(Order, Order.id == Refund.order_id).where(Refund.order_id == order_id)
        if user_id is not None:
            stmt = stmt.where(Order.user_id == user_id)
        row = self.db.scalar(stmt)
        if row is None:
            raise CartError("Refund not found", 404)
        return row

    def expire(self, limit=100, after_id=0):
        ids = list(self.db.scalars(select(Order.id).where(Order.status == "pending",
            Order.payment_due_at <= now(), Order.id > after_id).order_by(Order.id).limit(limit)))
        self.db.rollback()
        cancelled, skipped = [], []
        for order_id in ids:
            try:
                self.cancel(order_id, expired_only=True)
                cancelled.append(order_id)
            except CartError:
                skipped.append(order_id)
        return {"cancelled_order_ids": cancelled, "skipped_order_ids": skipped, "next_after_id": ids[-1] if len(ids) == limit else None}

    def transition(self, order_id, target):
        try:
            order = self._order(order_id)
            if order.status == target:
                self.db.commit()
                return order
            if {"paid": "processing", "processing": "shipped", "shipped": "delivered"}.get(order.status) != target:
                raise CartError("Invalid order status transition", 409)
            order.status = target
            self.db.commit()
            return order
        except Exception:
            self.db.rollback()
            raise

    def list_admin(self, status=None, offset=0, limit=50):
        stmt = select(Order).options(selectinload(Order.items))
        if status:
            stmt = stmt.where(Order.status == status)
        return list(self.db.scalars(stmt.order_by(Order.id.desc()).offset(offset).limit(limit)))
