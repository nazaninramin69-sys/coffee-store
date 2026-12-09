from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.core.config import Settings, get_settings
from app.schemas.commerce import CheckoutQuote
from app.models import User
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartRead, CheckoutRead, CheckoutRequest, OrderRead
from app.services.cart import CartError, CartService

router = APIRouter(tags=["Shopping Cart & Orders"])


def _handle(exc: CartError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _cart_read(cart) -> dict:
    items = []
    total_quantity = 0
    subtotal = 0
    for item in cart.items:
        variant = item.variant
        line_total = variant.price_toman * item.quantity
        total_quantity += item.quantity
        subtotal += line_total
        items.append({
            "id": item.id,
            "variant_id": variant.id,
            "sku": variant.sku,
            "product_name": variant.product.name,
            "weight_grams": variant.weight_grams,
            "grind_type": variant.grind_type,
            "unit_price_toman": variant.price_toman,
            "quantity": item.quantity,
            "line_total_toman": line_total,
            "available_quantity": 0,
        })
    return {
        "id": cart.id,
        "items": items,
        "total_quantity": total_quantity,
        "subtotal_toman": subtotal,
        "updated_at": cart.updated_at,
    }


@router.get("/cart", response_model=CartRead)
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        service = CartService(db, settings)
        cart = service.get_cart(user.id)
        result = _cart_read(cart)
        for row in result["items"]:
            row["available_quantity"] = service.available_quantity(row["variant_id"])
        return result
    except CartError as exc:
        _handle(exc)


@router.post("/cart/items", response_model=CartRead, status_code=status.HTTP_200_OK)
def add_cart_item(payload: CartItemAdd, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        service = CartService(db, settings)
        cart = service.add_item(user.id, payload.variant_id, payload.quantity)
        result = _cart_read(cart)
        for row in result["items"]:
            row["available_quantity"] = service.available_quantity(row["variant_id"])
        return result
    except CartError as exc:
        _handle(exc)


@router.patch("/cart/items/{item_id}", response_model=CartRead)
def update_cart_item(item_id: int, payload: CartItemUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        service = CartService(db, settings)
        cart = service.update_item(user.id, item_id, payload.quantity)
        result = _cart_read(cart)
        for row in result["items"]:
            row["available_quantity"] = service.available_quantity(row["variant_id"])
        return result
    except CartError as exc:
        _handle(exc)


@router.delete("/cart/items/{item_id}", response_model=CartRead)
def remove_cart_item(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        service = CartService(db, settings)
        cart = service.remove_item(user.id, item_id)
        result = _cart_read(cart)
        for row in result["items"]:
            row["available_quantity"] = service.available_quantity(row["variant_id"])
        return result
    except CartError as exc:
        _handle(exc)


@router.delete("/cart", response_model=CartRead)
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        service = CartService(db, settings)
        cart = service.clear(user.id)
        return _cart_read(cart)
    except CartError as exc:
        _handle(exc)


@router.post("/checkout/quote", response_model=CheckoutQuote)
def quote(payload: CheckoutRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        return CartService(db, settings).quote(user.id, payload.address_id, payload.coupon_code, payload.shipping_method_code)
    except CartError as exc:
        _handle(exc)


@router.post("/checkout", response_model=CheckoutRead, status_code=status.HTTP_201_CREATED)
def checkout(payload: CheckoutRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        service = CartService(db, settings)
        order = service.checkout(user.id, payload.address_id, payload.coupon_code, payload.shipping_method_code)
        return {"order": order, "message": "Order created and inventory reserved. Complete payment to proceed."}
    except CartError as exc:
        _handle(exc)


@router.get("/orders", response_model=list[OrderRead])
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return CartService(db, settings).list_orders(user.id)


@router.get("/orders/{order_id}", response_model=OrderRead)
def get_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        return CartService(db, settings).get_order(user.id, order_id)
    except CartError as exc:
        _handle(exc)


@router.post("/orders/{order_id}/cancel", response_model=OrderRead)
def cancel_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        return CartService(db, settings).cancel_order(user.id, order_id)
    except CartError as exc:
        _handle(exc)
