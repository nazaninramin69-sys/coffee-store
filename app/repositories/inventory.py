from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Inventory,
    InventoryMovement,
    InventoryReservation,
    ProductVariant,
    Warehouse,
)


class InventoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_variant(self, variant_id: int) -> ProductVariant | None:
        return self.db.get(ProductVariant, variant_id)

    def get_warehouse(self, code: str) -> Warehouse | None:
        return self.db.scalars(
            select(Warehouse).where(Warehouse.code == code)
        ).one_or_none()

    def get_inventory(
        self, warehouse_id: int, variant_id: int, *, for_update: bool = False
    ) -> Inventory | None:
        statement = (
            select(Inventory)
            .where(
                Inventory.warehouse_id == warehouse_id,
                Inventory.variant_id == variant_id,
            )
            .options(selectinload(Inventory.warehouse))
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).one_or_none()

    def get_reservation(
        self, reservation_id: int, *, for_update: bool = False
    ) -> InventoryReservation | None:
        statement = (
            select(InventoryReservation)
            .where(InventoryReservation.id == reservation_id)
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).one_or_none()

    def get_reservation_by_reference(
        self, inventory_id: int, reference_code: str
    ) -> InventoryReservation | None:
        statement = select(InventoryReservation).where(
            InventoryReservation.inventory_id == inventory_id,
            InventoryReservation.reference_code == reference_code,
        )
        return self.db.scalars(statement).one_or_none()

    def get_movement_by_reference(
        self, inventory_id: int, reference_code: str
    ) -> InventoryMovement | None:
        statement = select(InventoryMovement).where(
            InventoryMovement.inventory_id == inventory_id,
            InventoryMovement.reference_code == reference_code,
        )
        return self.db.scalars(statement).one_or_none()

    def list_variant_inventories(self, variant_id: int) -> list[Inventory]:
        statement = (
            select(Inventory)
            .where(Inventory.variant_id == variant_id)
            .options(selectinload(Inventory.warehouse))
            .order_by(Inventory.id)
        )
        return list(self.db.scalars(statement).all())

    def list_movements(
        self,
        variant_id: int,
        *,
        warehouse_code: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[InventoryMovement], int]:
        filters = [Inventory.variant_id == variant_id]
        if warehouse_code is not None:
            filters.append(Warehouse.code == warehouse_code)

        base = (
            select(InventoryMovement)
            .join(Inventory, InventoryMovement.inventory_id == Inventory.id)
            .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
            .where(*filters)
        )
        total = self.db.scalar(
            select(func.count()).select_from(base.subquery())
        ) or 0
        statement = (
            base.options(selectinload(InventoryMovement.inventory).selectinload(Inventory.warehouse))
            .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(statement).all()), total
