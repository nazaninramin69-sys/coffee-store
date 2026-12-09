from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user, require_admin_user
from app.api.v1.endpoints.payment import run, service
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import Coupon, User
from app.schemas.commerce import CouponRead, CouponWrite, ShippingRead, ShippingWrite, RefundRead, RefundRequest, CustomerRefundRead
from app.services.commerce import list_shipping, save_coupon, save_shipping
from app.services.payment import PaymentService

router = APIRouter(tags=["Promotions, Shipping & Refunds"])


@router.get("/admin/coupons", response_model=list[CouponRead])
def coupons(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
            _: User = Depends(require_admin_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Coupon).order_by(Coupon.id).offset(offset).limit(limit)))


@router.post("/admin/coupons", response_model=CouponRead, status_code=201)
def create_coupon(payload: CouponWrite, _: User = Depends(require_admin_user), db: Session = Depends(get_db)):
    return run(save_coupon, db, payload)


@router.put("/admin/coupons/{coupon_id}", response_model=CouponRead)
def update_coupon(coupon_id: int, payload: CouponWrite, _: User = Depends(require_admin_user), db: Session = Depends(get_db)):
    return run(save_coupon, db, payload, coupon_id)


@router.get("/shipping/methods", response_model=list[ShippingRead])
def shipping(_: User = Depends(get_current_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return list_shipping(db, settings)


@router.get("/admin/shipping/methods", response_model=list[ShippingRead])
def admin_shipping(_: User = Depends(require_admin_user), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return list_shipping(db, settings, active_only=False)


@router.post("/admin/shipping/methods", response_model=ShippingRead, status_code=201)
def create_shipping(payload: ShippingWrite, _: User = Depends(require_admin_user), db: Session = Depends(get_db)):
    return run(save_shipping, db, payload)


@router.put("/admin/shipping/methods/{method_id}", response_model=ShippingRead)
def update_shipping(method_id: int, payload: ShippingWrite, _: User = Depends(require_admin_user), db: Session = Depends(get_db)):
    return run(save_shipping, db, payload, method_id)


@router.post("/admin/orders/{order_id}/refund", response_model=RefundRead)
def refund(order_id: int, payload: RefundRequest, admin: User = Depends(require_admin_user), svc: PaymentService = Depends(service)):
    return run(svc.refund, order_id, admin.id, payload.reason)


@router.get("/orders/{order_id}/refund", response_model=CustomerRefundRead)
def customer_refund(order_id: int, user: User = Depends(get_current_user), svc: PaymentService = Depends(service)):
    return run(svc.get_refund, order_id, user.id)


@router.get("/admin/orders/{order_id}/refund", response_model=RefundRead)
def admin_refund(order_id: int, _: User = Depends(require_admin_user), svc: PaymentService = Depends(service)):
    return run(svc.get_refund, order_id)
