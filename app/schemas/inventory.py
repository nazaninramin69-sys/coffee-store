from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

WarehouseCode = str


class InventoryReservationCreate(BaseModel):
    quantity: int = Field(gt=0, le=1_000_000)
    warehouse_code: str = Field(default="MAIN", min_length=1, max_length=32)
    reference_code: str = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("warehouse_code", "reference_code")
    @classmethod
    def strip_identifiers(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class InventoryAdjustmentCreate(BaseModel):
    quantity_delta: int
    warehouse_code: str = Field(default="MAIN", min_length=1, max_length=32)
    reference_code: str = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("quantity_delta")
    @classmethod
    def validate_delta(cls, value: int) -> int:
        if value == 0 or abs(value) > 1_000_000:
            raise ValueError("quantity_delta must be non-zero and within 1,000,000 units")
        return value

    @field_validator("warehouse_code", "reference_code")
    @classmethod
    def strip_identifiers(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class InventoryReturnCreate(BaseModel):
    quantity: int = Field(gt=0, le=1_000_000)
    warehouse_code: str = Field(default="MAIN", min_length=1, max_length=32)
    reference_code: str = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("warehouse_code", "reference_code")
    @classmethod
    def strip_identifiers(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class InventoryBalanceRead(BaseModel):
    variant_id: int
    warehouse_code: str
    on_hand: int
    reserved: int
    available: int


class InventoryReservationRead(InventoryBalanceRead):
    reservation_id: int
    quantity: int
    reference_code: str
    status: Literal["active", "released", "fulfilled"]
    created_at: datetime


class InventoryReservationActionRead(InventoryBalanceRead):
    reservation_id: int
    quantity: int
    reference_code: str
    status: Literal["released", "fulfilled"]
    movement_id: int | None = None
    movement_type: str | None = None
    quantity_delta: int | None = None


class InventoryMovementRead(BaseModel):
    id: int
    movement_type: str
    quantity_delta: int
    reference_code: str | None
    note: str | None
    created_at: datetime
    warehouse_code: str


class InventoryMovementPage(BaseModel):
    items: list[InventoryMovementRead]
    total: int
    offset: int
    limit: int


class InventoryStockOperationRead(InventoryBalanceRead):
    movement_id: int
    movement_type: str
    quantity_delta: int
