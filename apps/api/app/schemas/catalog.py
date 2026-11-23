"""Request/response models for the owner catalog (API PRD sections 4–6)."""

from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, field_validator

# PostgreSQL `integer` upper bound; larger values would fail in the database, not validation.
INT4_MAX = 2_147_483_647

TaxonomyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(max_length=5000)]
# Strict: money and counts are integers. 1500.0 and "1500" are rejected (AGENTS rule 2).
PriceIdr = Annotated[int, Field(strict=True, gt=0, le=INT4_MAX)]
SizeEu = Annotated[int, Field(strict=True, ge=30, le=50)]
Stock = Annotated[int, Field(strict=True, ge=0, le=INT4_MAX)]
Color = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

PublicUrl = Callable[[str], str]


def _reject_null(value: object) -> object:
    if value is None:
        raise ValueError("may not be null")
    return value


# --- Categories and brands ------------------------------------------------------------


class CategoryRequest(BaseModel):
    name: TaxonomyName


class BrandRequest(BaseModel):
    name: TaxonomyName


class OwnerCategoryOut(BaseModel):
    id: UUID
    name: str
    slug: str
    product_count: int


class OwnerBrandOut(BaseModel):
    id: UUID
    name: str
    slug: str
    logo_url: str | None
    product_count: int


class CategoryRef(BaseModel):
    id: UUID
    name: str
    slug: str


class BrandRef(BaseModel):
    id: UUID
    name: str
    slug: str


# --- Uploads (ADR 0004) ---------------------------------------------------------------


class UploadUrlRequest(BaseModel):
    content_type: str
    size_bytes: Annotated[int, Field(strict=True, gt=0)]


class UploadUrlResponse(BaseModel):
    upload_url: str
    object_key: str
    expires_in: int


class ObjectKeyRequest(BaseModel):
    object_key: str


# --- Products, variants, images -------------------------------------------------------


class ImageOut(BaseModel):
    id: UUID
    url: str
    position: int
    is_default: bool


class OwnerVariantOut(BaseModel):
    id: UUID
    size_eu: int
    color: str
    sku: str
    stock: int


class OwnerProductListItem(BaseModel):
    id: UUID
    name: str
    slug: str
    price_idr: int
    category: CategoryRef
    brand: BrandRef
    default_image_url: str | None
    in_stock: bool
    is_active: bool
    variant_count: int
    total_stock: int


class OwnerProductDetail(OwnerProductListItem):
    description: str | None
    images: list[ImageOut]
    variants: list[OwnerVariantOut]


class OwnerProductPage(BaseModel):
    items: list[OwnerProductListItem]
    total: int
    limit: int
    offset: int


class ProductCreate(BaseModel):
    name: ProductName
    description: Description | None = None
    price_idr: PriceIdr
    category_id: UUID
    brand_id: UUID
    is_active: bool = False


class ProductUpdate(BaseModel):
    """Partial update. Only `description` may be set to null; omitted fields are unchanged."""

    name: ProductName | None = None
    description: Description | None = None
    price_idr: PriceIdr | None = None
    category_id: UUID | None = None
    brand_id: UUID | None = None
    is_active: bool | None = None

    _not_null = field_validator(
        "name", "price_idr", "category_id", "brand_id", "is_active", mode="after"
    )(_reject_null)


class VariantCreate(BaseModel):
    size_eu: SizeEu
    color: Color
    sku: Sku
    stock: Stock


class VariantUpdate(BaseModel):
    """Partial update. Omitted fields are unchanged; none may be set to null."""

    size_eu: SizeEu | None = None
    color: Color | None = None
    sku: Sku | None = None
    stock: Stock | None = None

    _not_null = field_validator("size_eu", "color", "sku", "stock", mode="after")(_reject_null)


class ImageOrderRequest(BaseModel):
    image_ids: list[UUID]
