"""Owner categories (OCAT-1 … OCAT-4)."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.core.db import violated_constraint
from app.core.errors import AppError
from app.core.slugs import unique_slug
from app.models import Category, Product
from app.schemas.catalog import OwnerCategoryOut

_NAME_INDEX = "uq_categories_lower_name"


def _not_found() -> AppError:
    return AppError(404, "CATEGORY_NOT_FOUND", "Category not found.")


def _name_taken() -> AppError:
    return AppError(409, "CATEGORY_NAME_TAKEN", "A category with this name already exists.")


def _product_count(session: Session, category_id: UUID) -> int:
    return session.exec(
        select(func.count()).select_from(Product).where(Product.category_id == category_id)
    ).one()


def _out(category: Category, product_count: int) -> OwnerCategoryOut:
    return OwnerCategoryOut(
        id=category.id, name=category.name, slug=category.slug, product_count=product_count
    )


def _get(session: Session, category_id: UUID) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise _not_found()
    return category


def _save(session: Session, category: Category, name: str) -> None:
    """Set name and slug, enforce the case-insensitive unique name, and commit."""
    clash = session.exec(
        select(Category.id)
        .where(func.lower(Category.name) == func.lower(name))
        .where(col(Category.id) != category.id)
    ).first()
    if clash is not None:
        raise _name_taken()

    # Compute the slug before touching the row: the query would autoflush a half-updated row.
    slug = unique_slug(session, Category, name, fallback="category", exclude_id=category.id)
    category.name, category.slug = name, slug
    session.add(category)
    try:
        session.commit()
    except IntegrityError as exc:  # concurrent create/rename with the same name
        session.rollback()
        if violated_constraint(exc) == _NAME_INDEX:
            raise _name_taken() from exc
        raise


def list_categories(session: Session) -> list[OwnerCategoryOut]:
    """OCAT-1: every category with its product count, sorted by name."""
    rows = session.exec(
        select(Category, func.count(col(Product.id)))
        .outerjoin(Product, col(Product.category_id) == Category.id)
        .group_by(col(Category.id))
        .order_by(func.lower(Category.name), col(Category.name))
    ).all()
    return [_out(category, count) for category, count in rows]


def create_category(session: Session, *, name: str) -> OwnerCategoryOut:
    """OCAT-2."""
    category = Category(name=name, slug="")
    _save(session, category, name)
    return _out(category, 0)


def update_category(session: Session, category_id: UUID, *, name: str) -> OwnerCategoryOut:
    """OCAT-3: rename; the slug regenerates."""
    category = _get(session, category_id)
    _save(session, category, name)
    return _out(category, _product_count(session, category.id))


def delete_category(session: Session, category_id: UUID) -> None:
    """OCAT-4: refused while any product uses the category."""
    category = _get(session, category_id)
    in_use = AppError(409, "CATEGORY_IN_USE", "This category still has products.")
    if _product_count(session, category.id) > 0:
        raise in_use
    session.delete(category)
    try:
        session.commit()
    except IntegrityError as exc:  # a product was added concurrently (FK is RESTRICT)
        session.rollback()
        raise in_use from exc
