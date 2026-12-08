from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.admin_security import require_admin_api_key
from app.db.session import get_db
from app.models import Inventory, InventoryMovement, InventoryReservation
from app.schemas.inventory import (
    InventoryAdjustmentCreate,
    InventoryBalanceRead,
    InventoryMovementPage,
    InventoryMovementRead,
    InventoryReservationActionRead,
    InventoryReservationCreate,
    InventoryReservationRead,
    InventoryReturnCreate,
    InventoryStockOperationRead,
)
from app.services.admin_catalog import (
    AdminCatalogConflict,
    AdminCatalogNotFound,
    AdminCatalogValidationError,
)
from app.services.inventory import InventoryService

router = APIRouter(
    prefix="/admin",
    tags=["Admin Inventory"],
    dependencies=[Depends(require_admin_api_key)],
)


def _raise_http_error(exc: Exception) -> None:
    if isinstance(exc, AdminCatalogNotFound):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, AdminCatalogConflict):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if isinstance(exc, AdminCatalogValidationError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    raise exc


def _balance_read(inventory: Inventory, variant_id: int) -> InventoryBalanceRead:
    return InventoryBalanceRead(
        variant_id=variant_id,
        warehouse_code=inventory.warehouse.code,
        on_hand=inventory.on_hand,
        reserved=inventory.reserved,
        available=inventory.available,
    )


def _stock_operation_read(
    inventory: Inventory, variant_id: int, movement: InventoryMovement
) -> InventoryStockOperationRead:
    return InventoryStockOperationRead(
        variant_id=variant_id,
        warehouse_code=inventory.warehouse.code,
        on_hand=inventory.on_hand,
        reserved=inventory.reserved,
        available=inventory.available,
        movement_id=movement.id,
        movement_type=movement.movement_type,
        quantity_delta=movement.quantity_delta,
    )


@router.get(
    "/variants/{variant_id}/inventory",
    response_model=list[InventoryBalanceRead],
)
def get_variant_inventory(variant_id: int, db: Session = Depends(get_db)):
    try:
        inventories = InventoryService(db).get_balances(variant_id)
        return [_balance_read(item, variant_id) for item in inventories]
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/variants/{variant_id}/reservations",
    response_model=InventoryReservationRead,
    status_code=status.HTTP_201_CREATED,
)
def reserve_variant_stock(
    variant_id: int,
    payload: InventoryReservationCreate,
    db: Session = Depends(get_db),
):
    try:
        inventory, reservation = InventoryService(db).reserve(variant_id, payload)
        return InventoryReservationRead(
            variant_id=variant_id,
            warehouse_code=inventory.warehouse.code,
            on_hand=inventory.on_hand,
            reserved=inventory.reserved,
            available=inventory.available,
            reservation_id=reservation.id,
            quantity=reservation.quantity,
            reference_code=reservation.reference_code,
            status=reservation.status,
            created_at=reservation.created_at,
        )
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/reservations/{reservation_id}/release",
    response_model=InventoryReservationActionRead,
)
def release_inventory_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
):
    try:
        inventory, reservation = InventoryService(db).release(reservation_id)
        return InventoryReservationActionRead(
            variant_id=inventory.variant_id,
            warehouse_code=inventory.warehouse.code,
            on_hand=inventory.on_hand,
            reserved=inventory.reserved,
            available=inventory.available,
            reservation_id=reservation.id,
            quantity=reservation.quantity,
            reference_code=reservation.reference_code,
            status="released",
        )
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/reservations/{reservation_id}/fulfill",
    response_model=InventoryReservationActionRead,
)
def fulfill_inventory_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
):
    try:
        inventory, reservation, movement = InventoryService(db).fulfill(reservation_id)
        return InventoryReservationActionRead(
            variant_id=inventory.variant_id,
            warehouse_code=inventory.warehouse.code,
            on_hand=inventory.on_hand,
            reserved=inventory.reserved,
            available=inventory.available,
            reservation_id=reservation.id,
            quantity=reservation.quantity,
            reference_code=reservation.reference_code,
            status="fulfilled",
            movement_id=movement.id,
            movement_type=movement.movement_type,
            quantity_delta=movement.quantity_delta,
        )
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/variants/{variant_id}/stock-adjustments",
    response_model=InventoryStockOperationRead,
    status_code=status.HTTP_201_CREATED,
)
def adjust_variant_stock(
    variant_id: int,
    payload: InventoryAdjustmentCreate,
    db: Session = Depends(get_db),
):
    try:
        inventory, movement = InventoryService(db).adjust(variant_id, payload)
        return _stock_operation_read(inventory, variant_id, movement)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/variants/{variant_id}/stock-returns",
    response_model=InventoryStockOperationRead,
    status_code=status.HTTP_201_CREATED,
)
def return_variant_stock(
    variant_id: int,
    payload: InventoryReturnCreate,
    db: Session = Depends(get_db),
):
    try:
        inventory, movement = InventoryService(db).receive_return(variant_id, payload)
        return _stock_operation_read(inventory, variant_id, movement)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.get(
    "/variants/{variant_id}/movements",
    response_model=InventoryMovementPage,
)
def list_variant_movements(
    variant_id: int,
    warehouse_code: str | None = Query(default=None, min_length=1, max_length=32),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    try:
        movements, total = InventoryService(db).list_movements(
            variant_id,
            warehouse_code=warehouse_code,
            offset=offset,
            limit=limit,
        )
        return InventoryMovementPage(
            items=[
                InventoryMovementRead(
                    id=item.id,
                    movement_type=item.movement_type,
                    quantity_delta=item.quantity_delta,
                    reference_code=item.reference_code,
                    note=item.note,
                    created_at=item.created_at,
                    warehouse_code=item.inventory.warehouse.code,
                )
                for item in movements
            ],
            total=total,
            offset=offset,
            limit=limit,
        )
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)
