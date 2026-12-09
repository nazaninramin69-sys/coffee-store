from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from app.security.phone import normalize_iranian_phone


def clean_text(maximum):
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=maximum)


class AddressWrite(BaseModel):
    title: Annotated[str, clean_text(50)]
    recipient_name: Annotated[str, clean_text(150)]
    phone: str = Field(max_length=32)
    country: Literal["Iran"] = "Iran"
    city: Annotated[str, clean_text(100)]
    province: Annotated[str, clean_text(100)]
    address_line: Annotated[str, clean_text(500)]
    postal_code: str = Field(max_length=20)
    is_default: bool = False

    @field_validator("phone")
    @classmethod
    def phone_normalized(cls, value):
        return normalize_iranian_phone(value)

    @field_validator("postal_code")
    @classmethod
    def postal_normalized(cls, value):
        value = value.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        if len(value) != 10 or not value.isascii() or not value.isdecimal():
            raise ValueError("Postal code must contain ten digits")
        return value


class AddressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    recipient_name: str
    phone: str
    country: str
    city: str
    province: str | None
    address_line: str
    postal_code: str
    is_default: bool
