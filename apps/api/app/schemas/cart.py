from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.catalog import INT4_MAX
from app.schemas.public_catalog import ProductSummary, PublicVariant

Quantity = Annotated[int, Field(strict=True, ge=1, le=INT4_MAX)]


class CartItemUpdate(BaseModel):
    quantity: Quantity


class CartItemCreate(CartItemUpdate):
    variant_id: UUID


class CartItemOut(BaseModel):
    id: UUID
    quantity: int
    variant: PublicVariant
    product: ProductSummary
    available: bool
    line_total_idr: int


class CartOut(BaseModel):
    items: list[CartItemOut]
    subtotal_idr: int
