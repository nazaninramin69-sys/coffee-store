from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_admin_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import User
from app.schemas.cart import OrderRead
from app.schemas.payment import CallbackRequest, MockOutcome, OrderTransition, PaymentResult
from app.services.cart import CartError
from app.services.payment import PaymentService

router = APIRouter(tags=["Payments & Order Lifecycle"])


def service(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return PaymentService(db, settings)


def run(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except CartError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


def result(pair):
    order, payment = pair
    return {"order_id": order.id, "order_status": order.status, "payment": payment}


@router.post("/orders/{order_id}/payment", response_model=PaymentResult)
def start_payment(order_id: int, user: User = Depends(get_current_user), svc: PaymentService = Depends(service)):
    return result(run(svc.start, order_id, user.id))


@router.post("/payments/mock/{authority}/simulate", response_model=CallbackRequest)
def simulate_payment(authority: str, payload: MockOutcome, user: User = Depends(get_current_user), svc: PaymentService = Depends(service)):
    proof = run(svc.simulate, authority, user.id, payload.outcome)
    return {"authority": authority, "outcome": payload.outcome, "proof": proof}


@router.post("/payments/mock/callback", response_model=PaymentResult)
def payment_callback(payload: CallbackRequest, svc: PaymentService = Depends(service)):
    return result(run(svc.callback, payload.authority, payload.outcome, payload.proof))


@router.get("/admin/orders", response_model=list[OrderRead])
def admin_list_orders(status: str | None = None, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                      _: User = Depends(require_admin_user), svc: PaymentService = Depends(service)):
    return svc.list_admin(status, offset, limit)


@router.post("/admin/orders/expire")
def expire_orders(limit: int = Query(100, ge=1, le=1000), after_id: int = Query(0, ge=0),
                  _: User = Depends(require_admin_user), svc: PaymentService = Depends(service)):
    return run(svc.expire, limit, after_id)


@router.patch("/admin/orders/{order_id}/status", response_model=OrderRead)
def transition_order(order_id: int, payload: OrderTransition, _: User = Depends(require_admin_user), svc: PaymentService = Depends(service)):
    return run(svc.transition, order_id, payload.status)


@router.post("/admin/orders/{order_id}/cancel", response_model=OrderRead)
def admin_cancel(order_id: int, _: User = Depends(require_admin_user), svc: PaymentService = Depends(service)):
    return run(svc.cancel, order_id)
