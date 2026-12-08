from pydantic import BaseModel, ConfigDict, Field


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    description: str | None


class ProductVariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    weight_grams: int
    grind_type: str
    price_toman: int = Field(description="Price in integer Toman")
    is_active: bool
    in_stock: bool


class ProductListItem(BaseModel):
    id: int
    name: str
    slug: str
    origin_country: str
    origin_region: str | None
    processing: str
    variants: list[ProductVariantRead]


class ProductDetail(ProductListItem):
    description: str | None
    variety: str | None
    altitude: int | None
    tasting_notes: str | None
    categories: list[CategoryRead]
