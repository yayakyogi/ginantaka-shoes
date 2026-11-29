"""Customer carts and cart items (docs/data-model.md)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Integer, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.models.base import created_at_field, fk_field, id_field, updated_at_field


class Cart(SQLModel, table=True):
    __tablename__ = "carts"
    __table_args__ = (UniqueConstraint("user_id"),)

    id: UUID = id_field()
    user_id: UUID = fk_field("users.id", ondelete="CASCADE", index=False)
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()


class CartItem(SQLModel, table=True):
    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "variant_id"),
        CheckConstraint("quantity >= 1", name="quantity_positive"),
    )

    id: UUID = id_field()
    cart_id: UUID = fk_field("carts.id", ondelete="CASCADE", index=False)
    variant_id: UUID = fk_field("product_variants.id", ondelete="CASCADE")
    quantity: int = Field(sa_type=Integer)
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()
