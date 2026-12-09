from typing import Literal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    amount_toman: int
    payment_method: str
    status: str
    authority: str | None
    transaction_id: str | None
    created_at: datetime


class PaymentResult(BaseModel):
    order_id: int
    order_status: str
    payment: PaymentRead | None


class MockOutcome(BaseModel):
    outcome: Literal["success", "failure"]


class CallbackRequest(MockOutcome):
    authority: str = Field(min_length=10, max_length=100)
    proof: str = Field(pattern=r"^[0-9a-f]{64}$")


class OrderTransition(BaseModel):
    status: Literal["processing", "shipped", "delivered"]
