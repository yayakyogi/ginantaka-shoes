from uuid import UUID

from pydantic import BaseModel

from app.schemas.catalog import BrandRef, CategoryRef, ImageOut


class PublicBrand(BrandRef):
    logo_url: str | None


class PublicVariant(BaseModel):
    id: UUID
    size_eu: int
    color: str
    stock: int


class ProductSummary(BaseModel):
    id: UUID
    name: str
    slug: str
    price_idr: int
    default_image_url: str | None


class PublicProductItem(ProductSummary):
    brand: BrandRef
    category: CategoryRef
    in_stock: bool


class PublicProductDetail(PublicProductItem):
    description: str | None
    images: list[ImageOut]
    variants: list[PublicVariant]


class PublicProductPage(BaseModel):
    items: list[PublicProductItem]
    total: int
    limit: int
    offset: int
