from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_MONEY = 10**12


class CouponWrite(BaseModel):
    code: str = Field(min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$")
    discount_type: Literal["percentage", "fixed"]
    discount_value: int = Field(gt=0, le=MAX_MONEY)
    minimum_order_amount_toman: int = Field(default=0, ge=0, le=MAX_MONEY)
    maximum_discount_toman: int | None = Field(default=None, gt=0, le=MAX_MONEY)
    usage_limit: int | None = Field(default=None, gt=0, le=2_000_000_000)
    per_user_limit: int | None = Field(default=None, gt=0, le=2_000_000_000)
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value):
        return value.upper()

    @field_validator("starts_at", "expires_at")
    @classmethod
    def timezone_required(cls, value):
        if value is not None and value.utcoffset() is None:
            raise ValueError("Timezone required")
        return value.astimezone(timezone.utc) if value is not None else None

    @model_validator(mode="after")
    def limits(self):
        if self.discount_type == "percentage" and self.discount_value > 10000:
            raise ValueError("Percentage is in basis points, maximum 10000")
        if self.starts_at and self.expires_at and self.expires_at <= self.starts_at:
            raise ValueError("Expiration must follow start")
        return self


class CouponRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    discount_type: str
    discount_value: int
    minimum_order_amount_toman: int
    maximum_discount_toman: int | None
    usage_limit: int | None
    per_user_limit: int | None
    starts_at: datetime | None
    expires_at: datetime | None
    is_active: bool
    used_count: int


class ShippingWrite(BaseModel):
    code: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=100)
    base_toman: int = Field(ge=0, le=MAX_MONEY)
    per_kg_toman: int = Field(ge=0, le=MAX_MONEY)
    free_threshold_toman: int | None = Field(default=None, ge=0, le=MAX_MONEY)
    max_weight_grams: int | None = Field(default=None, gt=0, le=2_000_000_000)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value):
        return value.upper()

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if not value.strip():
            raise ValueError("Name must not be blank")
        return value.strip()


class ShippingRead(ShippingWrite):
    model_config = ConfigDict(from_attributes=True)
    id: int | None = None


class CheckoutQuote(BaseModel):
    subtotal_toman: int
    discount_amount_toman: int
    shipping_cost_toman: int
    total_toman: int
    total_weight_grams: int
    shipping_method_code: str
    shipping_method_name: str


class RefundRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value):
        if len(value.strip()) < 3:
            raise ValueError("Reason is required")
        return value.strip()


class RefundRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_id: int
    payment_id: int
    admin_id: int
    amount_toman: int
    reason: str
    provider_reference: str
    created_at: datetime


class CustomerRefundRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_id: int
    amount_toman: int
    created_at: datetime
