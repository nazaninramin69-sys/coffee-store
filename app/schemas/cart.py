from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CartItemAdd(BaseModel):
    variant_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0, le=99)


class CartItemRead(BaseModel):
    id: int
    variant_id: int
    sku: str
    product_name: str
    weight_grams: int
    grind_type: str
    unit_price_toman: int
    quantity: int
    line_total_toman: int
    available_quantity: int


class CartRead(BaseModel):
    id: int
    items: list[CartItemRead]
    total_quantity: int
    subtotal_toman: int
    updated_at: datetime


class CheckoutRequest(BaseModel):
    address_id: int = Field(gt=0)
    coupon_code: str | None = Field(default=None, max_length=50)
    shipping_method_code: str | None = Field(default=None, min_length=1, max_length=40)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    variant_id: int
    product_name: str
    product_weight_grams: int
    product_origin_country: str
    product_processing: str
    variant_sku: str
    variant_grind_type: str
    quantity: int
    unit_price_toman: int
    total_price_toman: int


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_number: str
    status: str
    shipping_recipient: str
    shipping_phone: str
    shipping_country: str
    shipping_city: str
    shipping_province: str | None
    shipping_address: str
    shipping_postal_code: str
    subtotal_toman: int
    discount_amount_toman: int
    shipping_cost_toman: int
    total_toman: int
    items: list[OrderItemRead]
    created_at: datetime
    payment_due_at: datetime | None = None
    coupon_code_snapshot: str | None = None
    shipping_method_code: str | None = None
    shipping_method_name: str | None = None


class CheckoutRead(BaseModel):
    order: OrderRead
    message: str
