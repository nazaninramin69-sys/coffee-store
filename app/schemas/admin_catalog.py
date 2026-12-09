from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

GrindType = Literal[
    "whole_bean",
    "espresso",
    "moka_pot",
    "filter",
    "french_press",
    "cold_brew",
    "turkish",
    "other",
]


class VariantCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    weight_grams: int = Field(gt=0, le=100_000)
    grind_type: GrindType
    price_toman: int = Field(gt=0, le=9_000_000_000_000_000_000)
    unit_cost_toman: int | None = Field(default=None, ge=0, le=9_000_000_000_000_000_000)

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("SKU cannot be blank")
        return value


class VariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    weight_grams: int | None = Field(default=None, gt=0, le=100_000)
    grind_type: GrindType | None = None
    price_toman: int | None = Field(default=None, gt=0, le=9_000_000_000_000_000_000)
    unit_cost_toman: int | None = Field(default=None, ge=0, le=9_000_000_000_000_000_000)
    is_active: bool | None = None

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().upper()
        if not value:
            raise ValueError("SKU cannot be blank")
        return value


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    slug: str = Field(min_length=1, max_length=180, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = None
    origin_country: str = Field(min_length=1, max_length=100)
    origin_region: str | None = Field(default=None, max_length=150)
    variety: str | None = Field(default=None, max_length=150)
    altitude: int | None = Field(default=None, gt=0)
    processing: str = Field(min_length=1, max_length=100)
    tasting_notes: str | None = None
    category_ids: list[int] = Field(default_factory=list, max_length=50)
    variants: list[VariantCreate] = Field(min_length=1, max_length=100)

    @field_validator("name", "origin_country", "processing")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    slug: str | None = Field(default=None, min_length=1, max_length=180, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = None
    origin_country: str | None = Field(default=None, min_length=1, max_length=100)
    origin_region: str | None = Field(default=None, max_length=150)
    variety: str | None = Field(default=None, max_length=150)
    altitude: int | None = Field(default=None, gt=0)
    processing: str | None = Field(default=None, min_length=1, max_length=100)
    tasting_notes: str | None = None
    category_ids: list[int] | None = Field(default=None, max_length=50)
    is_active: bool | None = None


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Category name cannot be blank")
        return value


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=1, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = None


class CategoryAdminRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    description: str | None


class VariantAdminRead(BaseModel):
    id: int
    sku: str
    weight_grams: int
    grind_type: str
    price_toman: int
    unit_cost_toman: int | None
    is_active: bool
    on_hand: int
    reserved: int
    available: int


class ProductAdminRead(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None
    origin_country: str
    origin_region: str | None
    variety: str | None
    altitude: int | None
    processing: str
    tasting_notes: str | None
    is_active: bool
    categories: list[CategoryAdminRead]
    variants: list[VariantAdminRead]


class InventoryReceiptCreate(BaseModel):
    quantity: int = Field(gt=0, le=1_000_000)
    warehouse_code: str = Field(default="MAIN", min_length=1, max_length=32)
    reference_code: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("warehouse_code")
    @classmethod
    def normalize_warehouse_code(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("warehouse_code cannot be blank")
        return value

    @field_validator("reference_code")
    @classmethod
    def normalize_reference_code(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("reference_code cannot be blank")
        return value


class InventoryReceiptRead(BaseModel):
    variant_id: int
    warehouse_code: str
    on_hand: int
    reserved: int
    available: int
    movement_id: int
    movement_type: str
    quantity_delta: int
