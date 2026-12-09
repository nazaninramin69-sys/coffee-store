from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models import Coupon, ShippingMethod


def standard_shipping(settings):
    return ShippingMethod(code="STANDARD", name="Standard shipping", base_toman=settings.shipping_base_toman,
        per_kg_toman=settings.shipping_per_kg_toman, free_threshold_toman=settings.free_shipping_threshold_toman,
        is_active=True)


def list_shipping(db, settings, active_only=True):
    rows = list(db.scalars(select(ShippingMethod).order_by(ShippingMethod.code)))
    if not any(row.code == "STANDARD" for row in rows):
        rows.insert(0, standard_shipping(settings))
    return [row for row in rows if row.is_active or not active_only]


def shipping_price(db, settings, code, subtotal, weight, *, lock=False):
    from app.services.cart import CartError
    code = (code or "STANDARD").strip().upper()
    stmt = select(ShippingMethod).where(ShippingMethod.code == code)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    method = db.scalar(stmt)
    if method is None and code == "STANDARD":
        method = standard_shipping(settings)
    if method is None or not method.is_active:
        raise CartError("Shipping method is not available", 422)
    if method.max_weight_grams is not None and weight > method.max_weight_grams:
        raise CartError("Order exceeds shipping method weight limit", 422)
    if method.free_threshold_toman is not None and subtotal >= method.free_threshold_toman:
        return method, 0
    return method, method.base_toman + ((weight + 999) // 1000) * method.per_kg_toman


def save_coupon(db, payload, coupon_id=None):
    from app.services.cart import CartError
    try:
        values = payload.model_dump()
        if coupon_id is None:
            row = Coupon(**values)
            db.add(row)
        else:
            row = db.get(Coupon, coupon_id, with_for_update=True, populate_existing=True)
            if row is None:
                raise CartError("Coupon not found", 404)
            if row.code.upper() != values["code"]:
                raise CartError("Coupon code is immutable; create a new coupon", 409)
            if values["usage_limit"] is not None and values["usage_limit"] < row.used_count:
                raise CartError("Usage limit cannot be below current usage", 409)
            # Keep exact legacy code, but all lookups are case-insensitive.
            values.pop("code")
            for key, value in values.items():
                setattr(row, key, value)
        db.commit()
        return row
    except IntegrityError as exc:
        db.rollback()
        raise CartError("Coupon code already exists or values conflict", 409) from exc
    except Exception:
        db.rollback()
        raise


def save_shipping(db, payload, method_id=None):
    from app.services.cart import CartError
    try:
        values = payload.model_dump()
        if method_id is None:
            row = ShippingMethod(**values)
            db.add(row)
        else:
            row = db.get(ShippingMethod, method_id, with_for_update=True, populate_existing=True)
            if row is None:
                raise CartError("Shipping method not found", 404)
            if row.code != values["code"]:
                raise CartError("Shipping method code is immutable", 409)
            for key, value in values.items():
                setattr(row, key, value)
        db.commit()
        return row
    except IntegrityError as exc:
        db.rollback()
        raise CartError("Shipping method code already exists or values conflict", 409) from exc
    except Exception:
        db.rollback()
        raise
