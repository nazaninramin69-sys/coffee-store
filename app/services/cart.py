from datetime import datetime, timezone
from math import ceil
import secrets

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.models import (
    Address, Cart, CartItem, Coupon, Inventory, InventoryReservation,
    Order, OrderItem, ProductVariant, Warehouse,
)


class CartError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class CartService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()

    def _cart(self, user_id: int, *, create: bool = True, lock: bool = False) -> Cart | None:
        statement = select(Cart).where(Cart.user_id == user_id).options(
            selectinload(Cart.items).selectinload(CartItem.variant).selectinload(ProductVariant.product)
        )
        if lock:
            statement = statement.with_for_update()
        cart = self.db.scalar(statement)
        if cart is None and create:
            cart = Cart(user_id=user_id)
            self.db.add(cart)
            try:
                self.db.flush()
            except IntegrityError:
                self.db.rollback()
                cart = self.db.scalar(statement)
        return cart

    def available_quantity(self, variant_id: int) -> int:
        value = self.db.scalar(
            select(func.coalesce(func.sum(Inventory.on_hand - Inventory.reserved), 0))
            .join(Warehouse, Warehouse.id == Inventory.warehouse_id)
            .where(
                Inventory.variant_id == variant_id,
                Warehouse.code == self.settings.checkout_warehouse_code,
                Warehouse.is_active.is_(True),
            )
        )
        return int(value or 0)

    def get_cart(self, user_id: int) -> Cart:
        cart = self._cart(user_id)
        self.db.commit()
        return cart

    def add_item(self, user_id: int, variant_id: int, quantity: int) -> Cart:
        variant = self.db.scalar(
            select(ProductVariant).options(selectinload(ProductVariant.product)).where(ProductVariant.id == variant_id)
        )
        if variant is None or not variant.is_active or not variant.product.is_active:
            raise CartError("Product variant is unavailable", 404)
        cart = self._cart(user_id, lock=True)
        item = next((row for row in cart.items if row.variant_id == variant_id), None)
        new_quantity = quantity + (item.quantity if item else 0)
        if new_quantity > self.available_quantity(variant_id):
            raise CartError("Requested quantity exceeds available stock", 409)
        if new_quantity > 99:
            raise CartError("Maximum quantity per cart item is 99", 422)
        if item:
            item.quantity = new_quantity
        else:
            cart.items.append(CartItem(variant_id=variant_id, quantity=quantity))
        cart.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return self._cart(user_id, create=False)

    def update_item(self, user_id: int, item_id: int, quantity: int) -> Cart:
        cart = self._cart(user_id, lock=True)
        item = next((row for row in cart.items if row.id == item_id), None)
        if item is None:
            raise CartError("Cart item not found", 404)
        if not item.variant.is_active or not item.variant.product.is_active:
            raise CartError("Product variant is unavailable", 409)
        if quantity > self.available_quantity(item.variant_id):
            raise CartError("Requested quantity exceeds available stock", 409)
        item.quantity = quantity
        cart.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return self._cart(user_id, create=False)

    def remove_item(self, user_id: int, item_id: int) -> Cart:
        cart = self._cart(user_id, lock=True)
        item = next((row for row in cart.items if row.id == item_id), None)
        if item is None:
            raise CartError("Cart item not found", 404)
        cart.items.remove(item)
        cart.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return self._cart(user_id, create=False)

    def clear(self, user_id: int) -> Cart:
        cart = self._cart(user_id, lock=True)
        cart.items.clear()
        cart.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return self._cart(user_id, create=False)

    @staticmethod
    def _aware(value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    def _coupon_discount(self, code: str | None, subtotal: int) -> tuple[Coupon | None, int]:
        if not code:
            return None, 0
        coupon = self.db.scalar(select(Coupon).where(func.lower(Coupon.code) == code.strip().lower()).with_for_update())
        if coupon is None or not coupon.is_active:
            raise CartError("Coupon is invalid or inactive", 422)
        now = datetime.now(timezone.utc)
        starts = self._aware(coupon.starts_at)
        expires = self._aware(coupon.expires_at)
        if starts and starts > now:
            raise CartError("Coupon is not active yet", 422)
        if expires and expires <= now:
            raise CartError("Coupon has expired", 422)
        if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
            raise CartError("Coupon usage limit has been reached", 422)
        if subtotal < coupon.minimum_order_amount_toman:
            raise CartError("Order does not meet the coupon minimum amount", 422)
        if coupon.discount_type == "percentage":
            discount = subtotal * coupon.discount_value // 10000
        else:
            discount = coupon.discount_value
        return coupon, min(discount, subtotal)

    def checkout(self, user_id: int, address_id: int, coupon_code: str | None = None) -> Order:
        try:
            cart = self._cart(user_id, create=False, lock=True)
            if cart is None or not cart.items:
                raise CartError("Your cart is empty", 409)
            address = self.db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user_id))
            if address is None:
                raise CartError("Shipping address not found", 404)

            warehouse = self.db.scalar(select(Warehouse).where(
                Warehouse.code == self.settings.checkout_warehouse_code,
                Warehouse.is_active.is_(True),
            ))
            if warehouse is None:
                raise CartError("Checkout warehouse is not configured or inactive", 503)

            items = sorted(cart.items, key=lambda row: row.variant_id)
            inventory_by_variant: dict[int, Inventory] = {}
            subtotal = 0
            total_weight = 0
            for item in items:
                variant = self.db.scalar(
                    select(ProductVariant).options(selectinload(ProductVariant.product))
                    .where(ProductVariant.id == item.variant_id)
                )
                if variant is None or not variant.is_active or not variant.product.is_active:
                    raise CartError(f"Variant {item.variant_id} is no longer available", 409)
                inventory = self.db.scalar(
                    select(Inventory).where(
                        Inventory.variant_id == variant.id,
                        Inventory.warehouse_id == warehouse.id,
                    ).with_for_update()
                )
                if inventory is None or inventory.on_hand - inventory.reserved < item.quantity:
                    available = 0 if inventory is None else inventory.on_hand - inventory.reserved
                    raise CartError(
                        f"Insufficient stock for {variant.sku}: requested {item.quantity}, available {available}", 409
                    )
                inventory_by_variant[variant.id] = inventory
                subtotal += variant.price_toman * item.quantity
                total_weight += variant.weight_grams * item.quantity

            coupon, discount = self._coupon_discount(coupon_code, subtotal)
            discounted_subtotal = subtotal - discount
            if subtotal >= self.settings.free_shipping_threshold_toman:
                shipping = 0
            else:
                shipping = self.settings.shipping_base_toman + ceil(total_weight / 1000) * self.settings.shipping_per_kg_toman
            total = discounted_subtotal + shipping
            order_number = f"CS-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(5).upper()}"
            order = Order(
                order_number=order_number,
                user_id=user_id,
                shipping_recipient=address.recipient_name,
                shipping_phone=address.phone,
                shipping_country=address.country,
                shipping_city=address.city,
                shipping_province=address.province,
                shipping_address=address.address_line,
                shipping_postal_code=address.postal_code,
                coupon_id=coupon.id if coupon else None,
                status="pending",
                subtotal_toman=subtotal,
                discount_amount_toman=discount,
                shipping_cost_toman=shipping,
                total_toman=total,
            )
            self.db.add(order)
            self.db.flush()

            for item in items:
                variant = item.variant
                inventory = inventory_by_variant[variant.id]
                inventory.reserved += item.quantity
                self.db.add(InventoryReservation(
                    inventory_id=inventory.id,
                    quantity=item.quantity,
                    reference_code=order_number,
                    status="active",
                    note=f"Checkout reservation for order {order_number}",
                ))
                self.db.add(OrderItem(
                    order_id=order.id,
                    variant_id=variant.id,
                    product_name=variant.product.name,
                    product_weight_grams=variant.weight_grams,
                    product_origin_country=variant.product.origin_country,
                    product_processing=variant.product.processing,
                    variant_sku=variant.sku,
                    variant_grind_type=variant.grind_type,
                    quantity=item.quantity,
                    unit_price_toman=variant.price_toman,
                    total_price_toman=variant.price_toman * item.quantity,
                ))
            if coupon:
                coupon.used_count += 1
            cart.items.clear()
            cart.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            return self.get_order(user_id, order.id)
        except CartError:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise CartError("Checkout could not be completed due to a conflicting update; retry", 409) from exc
        except Exception:
            self.db.rollback()
            raise

    def list_orders(self, user_id: int) -> list[Order]:
        return list(self.db.scalars(
            select(Order).where(Order.user_id == user_id).options(selectinload(Order.items))
            .order_by(Order.created_at.desc(), Order.id.desc())
        ).all())

    def get_order(self, user_id: int, order_id: int) -> Order:
        order = self.db.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == user_id)
            .options(selectinload(Order.items))
        )
        if order is None:
            raise CartError("Order not found", 404)
        return order

    def cancel_order(self, user_id: int, order_id: int) -> Order:
        try:
            order = self.db.scalar(
                select(Order).where(Order.id == order_id, Order.user_id == user_id).with_for_update()
            )
            if order is None:
                raise CartError("Order not found", 404)
            if order.status != "pending":
                raise CartError("Only pending orders can be cancelled", 409)
            reservations = list(self.db.scalars(
                select(InventoryReservation).where(
                    InventoryReservation.reference_code == order.order_number,
                    InventoryReservation.status == "active",
                ).with_for_update()
            ).all())
            for reservation in reservations:
                inventory = self.db.get(Inventory, reservation.inventory_id, with_for_update=True)
                if inventory is None or inventory.reserved < reservation.quantity:
                    raise CartError("Inventory reservation is inconsistent; cancellation stopped", 409)
                inventory.reserved -= reservation.quantity
                reservation.status = "released"
                reservation.released_at = datetime.now(timezone.utc)
            if order.coupon_id is not None:
                coupon = self.db.get(Coupon, order.coupon_id, with_for_update=True)
                if coupon is not None and coupon.used_count > 0:
                    coupon.used_count -= 1
            order.status = "cancelled"
            self.db.commit()
            return self.get_order(user_id, order_id)
        except CartError:
            self.db.rollback()
            raise
