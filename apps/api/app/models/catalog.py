"""Catalog tables (docs/data-model.md): categories, brands, products, variants, images."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlmodel import Field, SQLModel

from app.models.base import created_at_field, fk_field, id_field, updated_at_field


def _bool_field() -> Any:
    return Field(default=False, sa_column=Column(Boolean, nullable=False, server_default=false()))


class Category(SQLModel, table=True):
    __tablename__ = "categories"
    __table_args__ = (Index("uq_categories_lower_name", func.lower(text("name")), unique=True),)

    id: UUID = id_field()
    name: str = Field(sa_type=Text)
    slug: str = Field(sa_type=Text, unique=True)
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()


class Brand(SQLModel, table=True):
    __tablename__ = "brands"
    __table_args__ = (Index("uq_brands_lower_name", func.lower(text("name")), unique=True),)

    id: UUID = id_field()
    name: str = Field(sa_type=Text)
    slug: str = Field(sa_type=Text, unique=True)
    logo_key: str | None = Field(default=None, sa_type=Text, nullable=True)
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()


class Product(SQLModel, table=True):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("price_idr > 0", name="price_idr_positive"),)

    id: UUID = id_field()
    name: str = Field(sa_type=Text)
    slug: str = Field(sa_type=Text, unique=True)
    description: str | None = Field(default=None, sa_type=Text, nullable=True)
    price_idr: int = Field(sa_type=Integer)
    category_id: UUID = fk_field("categories.id", ondelete="RESTRICT")
    brand_id: UUID = fk_field("brands.id", ondelete="RESTRICT")
    is_active: bool = _bool_field()
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()


class ProductVariant(SQLModel, table=True):
    __tablename__ = "product_variants"
    __table_args__ = (
        UniqueConstraint("product_id", "size_eu", "color"),
        CheckConstraint("size_eu BETWEEN 30 AND 50", name="size_eu_range"),
        CheckConstraint("stock >= 0", name="stock_non_negative"),
    )

    id: UUID = id_field()
    # Covered by the (product_id, size_eu, color) unique index.
    product_id: UUID = fk_field("products.id", ondelete="CASCADE", index=False)
    size_eu: int = Field(sa_type=Integer)
    color: str = Field(sa_type=Text)
    sku: str = Field(sa_type=Text, unique=True)
    stock: int = Field(sa_type=Integer)
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()


class ProductImage(SQLModel, table=True):
    __tablename__ = "product_images"
    __table_args__ = (
        # Exactly one default per product (docs/data-model.md → product_images).
        Index(
            "uq_product_images_one_default",
            "product_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
        CheckConstraint("position >= 0", name="position_non_negative"),
    )

    id: UUID = id_field()
    product_id: UUID = fk_field("products.id", ondelete="CASCADE")
    object_key: str = Field(sa_type=Text)
    position: int = Field(sa_type=Integer)
    is_default: bool = _bool_field()
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()
