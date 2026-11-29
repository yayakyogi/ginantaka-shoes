"""Importing this package registers every table on SQLModel.metadata (used by Alembic)."""

from app.models.auth import PasswordReset, RefreshToken
from app.models.cart import Cart, CartItem
from app.models.catalog import Brand, Category, Product, ProductImage, ProductVariant
from app.models.user import Role, User

__all__ = [
    "Brand",
    "Cart",
    "CartItem",
    "Category",
    "PasswordReset",
    "Product",
    "ProductImage",
    "ProductVariant",
    "RefreshToken",
    "Role",
    "User",
]
