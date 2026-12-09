from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Inventory, InventoryMovement, InventoryReservation, Order
from app.repositories.inventory import InventoryRepository
from app.services.admin_catalog import (
    AdminCatalogConflict,
    AdminCatalogNotFound,
    AdminCatalogValidationError,
)
from app.schemas.inventory import (
    InventoryAdjustmentCreate,
    InventoryReservationCreate,
    InventoryReturnCreate,
)


class InventoryService:
    """Transactional inventory use cases.

    Physical stock changes are recorded in InventoryMovement. Reservations only
    change the reserved balance and have their own lifecycle/audit record.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = InventoryRepository(db)

    def _commit(self) -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AdminCatalogConflict(
                "A duplicate reference or database constraint was violated"
            ) from exc

    def _get_locked_inventory(self, variant_id: int, warehouse_code: str) -> Inventory:
        variant = self.repository.get_variant(variant_id)
        if variant is None:
            raise AdminCatalogNotFound("Variant not found")
        if not variant.is_active:
            raise AdminCatalogValidationError("Cannot change stock for an inactive variant")

        warehouse = self.repository.get_warehouse(warehouse_code)
        if warehouse is None:
            raise AdminCatalogNotFound("Warehouse not found")
        if not warehouse.is_active:
            raise AdminCatalogValidationError("Warehouse is inactive")

        inventory = self.repository.get_inventory(
            warehouse.id, variant.id, for_update=True
        )
        if inventory is None:
            raise AdminCatalogNotFound(
                "Inventory record not found for this variant and warehouse"
            )
        return inventory

    @staticmethod
    def _ensure_unique_movement_reference(
        repository: InventoryRepository, inventory_id: int, reference_code: str
    ) -> None:
        if repository.get_movement_by_reference(inventory_id, reference_code):
            raise AdminCatalogConflict("This inventory reference_code has already been used")

    @staticmethod
    def _ensure_unique_reservation_reference(
        repository: InventoryRepository, inventory_id: int, reference_code: str
    ) -> None:
        if repository.get_reservation_by_reference(inventory_id, reference_code):
            raise AdminCatalogConflict("This reservation reference_code has already been used")

    def get_balances(self, variant_id: int) -> list[Inventory]:
        if self.repository.get_variant(variant_id) is None:
            raise AdminCatalogNotFound("Variant not found")
        return self.repository.list_variant_inventories(variant_id)

    def reserve(
        self, variant_id: int, payload: InventoryReservationCreate
    ) -> tuple[Inventory, InventoryReservation]:
        inventory = self._get_locked_inventory(variant_id, payload.warehouse_code)
        if payload.reference_code.startswith("CS-"):
            raise AdminCatalogConflict("Order references are reserved for checkout")
        self._ensure_unique_reservation_reference(
            self.repository, inventory.id, payload.reference_code
        )
        available = inventory.on_hand - inventory.reserved
        if available < payload.quantity:
            raise AdminCatalogConflict(
                f"Insufficient available stock: requested {payload.quantity}, available {available}"
            )

        reservation = InventoryReservation(
            inventory_id=inventory.id,
            quantity=payload.quantity,
            reference_code=payload.reference_code,
            note=payload.note,
            status="active",
        )
        inventory.reserved += payload.quantity
        self.db.add(reservation)
        self.db.flush()
        self._commit()
        return inventory, reservation

    def release(self, reservation_id: int) -> tuple[Inventory, InventoryReservation]:
        reservation = self.repository.get_reservation(reservation_id, for_update=True)
        if reservation is None:
            raise AdminCatalogNotFound("Reservation not found")
        if self.db.scalar(select(Order.id).where(Order.order_number == reservation.reference_code)) is not None:
            raise AdminCatalogConflict("Order reservations must be changed through order lifecycle")
        if reservation.status != "active":
            raise AdminCatalogConflict(
                f"Only active reservations can be released (current status: {reservation.status})"
            )

        inventory = self.db.get(Inventory, reservation.inventory_id, with_for_update=True)
        if inventory is None:
            raise AdminCatalogNotFound("Inventory record not found")
        if inventory.reserved < reservation.quantity:
            raise AdminCatalogConflict("Reserved inventory is inconsistent; release was stopped")

        inventory.reserved -= reservation.quantity
        reservation.status = "released"
        reservation.released_at = datetime.now(timezone.utc)
        self._commit()
        return inventory, reservation

    def fulfill(
        self, reservation_id: int
    ) -> tuple[Inventory, InventoryReservation, InventoryMovement]:
        reservation = self.repository.get_reservation(reservation_id, for_update=True)
        if reservation is None:
            raise AdminCatalogNotFound("Reservation not found")
        if self.db.scalar(select(Order.id).where(Order.order_number == reservation.reference_code)) is not None:
            raise AdminCatalogConflict("Order reservations must be changed through order lifecycle")
        if reservation.status != "active":
            raise AdminCatalogConflict(
                f"Only active reservations can be fulfilled (current status: {reservation.status})"
            )

        inventory = self.db.get(Inventory, reservation.inventory_id, with_for_update=True)
        if inventory is None:
            raise AdminCatalogNotFound("Inventory record not found")
        if inventory.reserved < reservation.quantity or inventory.on_hand < reservation.quantity:
            raise AdminCatalogConflict("Reserved inventory is inconsistent; fulfillment was stopped")

        inventory.reserved -= reservation.quantity
        inventory.on_hand -= reservation.quantity
        reservation.status = "fulfilled"
        reservation.fulfilled_at = datetime.now(timezone.utc)
        movement = InventoryMovement(
            inventory_id=inventory.id,
            movement_type="sale",
            quantity_delta=-reservation.quantity,
            reference_code=reservation.reference_code,
            note=reservation.note or "Fulfilled inventory reservation",
        )
        self.db.add(movement)
        self._commit()
        return inventory, reservation, movement

    def adjust(
        self, variant_id: int, payload: InventoryAdjustmentCreate
    ) -> tuple[Inventory, InventoryMovement]:
        inventory = self._get_locked_inventory(variant_id, payload.warehouse_code)
        self._ensure_unique_movement_reference(
            self.repository, inventory.id, payload.reference_code
        )
        resulting_on_hand = inventory.on_hand + payload.quantity_delta
        if resulting_on_hand < 0:
            raise AdminCatalogConflict("Adjustment would make on_hand negative")
        if resulting_on_hand < inventory.reserved:
            raise AdminCatalogConflict(
                "Adjustment cannot reduce on_hand below the currently reserved quantity"
            )

        inventory.on_hand = resulting_on_hand
        movement = InventoryMovement(
            inventory_id=inventory.id,
            movement_type="adjustment",
            quantity_delta=payload.quantity_delta,
            reference_code=payload.reference_code,
            note=payload.note,
        )
        self.db.add(movement)
        self._commit()
        return inventory, movement

    def receive_return(
        self, variant_id: int, payload: InventoryReturnCreate
    ) -> tuple[Inventory, InventoryMovement]:
        inventory = self._get_locked_inventory(variant_id, payload.warehouse_code)
        self._ensure_unique_movement_reference(
            self.repository, inventory.id, payload.reference_code
        )
        inventory.on_hand += payload.quantity
        movement = InventoryMovement(
            inventory_id=inventory.id,
            movement_type="return",
            quantity_delta=payload.quantity,
            reference_code=payload.reference_code,
            note=payload.note,
        )
        self.db.add(movement)
        self._commit()
        return inventory, movement

    def list_movements(
        self,
        variant_id: int,
        *,
        warehouse_code: str | None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[InventoryMovement], int]:
        if self.repository.get_variant(variant_id) is None:
            raise AdminCatalogNotFound("Variant not found")
        if warehouse_code is not None and self.repository.get_warehouse(warehouse_code) is None:
            raise AdminCatalogNotFound("Warehouse not found")
        return self.repository.list_movements(
            variant_id,
            warehouse_code=warehouse_code,
            offset=offset,
            limit=limit,
        )
