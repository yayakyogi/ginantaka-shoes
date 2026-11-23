"""Owner product variants (OVAR-1 … OVAR-3)."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.core.db import violated_constraint
from app.core.errors import AppError
from app.models import ProductVariant
from app.schemas.catalog import OwnerVariantOut, VariantCreate, VariantUpdate
from app.services.products import get_product, variant_out

_SIZE_COLOR_CONSTRAINT = "uq_product_variants_product_id_size_eu_color"
_SKU_CONSTRAINT = "uq_product_variants_sku"


def _variant_exists() -> AppError:
    return AppError(
        409, "VARIANT_EXISTS", "This product already has a variant with that size and color."
    )


def _sku_taken() -> AppError:
    return AppError(409, "SKU_TAKEN", "This SKU is already used by another variant.")


def _get(session: Session, variant_id: UUID) -> ProductVariant:
    variant = session.get(ProductVariant, variant_id)
    if variant is None:
        raise AppError(404, "VARIANT_NOT_FOUND", "Variant not found.")
    return variant


def _save(session: Session, variant: ProductVariant) -> None:
    """Enforce the size+color and SKU uniqueness rules, then commit."""
    others = select(ProductVariant.id).where(col(ProductVariant.id) != variant.id)
    same_size_color = others.where(
        ProductVariant.product_id == variant.product_id,
        ProductVariant.size_eu == variant.size_eu,
        ProductVariant.color == variant.color,
    )
    # No autoflush: the pending change must not hit the unique constraints before we check.
    with session.no_autoflush:
        if session.exec(same_size_color).first() is not None:
            raise _variant_exists()
        if session.exec(others.where(ProductVariant.sku == variant.sku)).first() is not None:
            raise _sku_taken()

    session.add(variant)
    try:
        session.commit()
    except IntegrityError as exc:  # concurrent write with the same values
        session.rollback()
        constraint = violated_constraint(exc)
        if constraint == _SIZE_COLOR_CONSTRAINT:
            raise _variant_exists() from exc
        if constraint == _SKU_CONSTRAINT:
            raise _sku_taken() from exc
        raise


def create_variant(session: Session, product_id: UUID, data: VariantCreate) -> OwnerVariantOut:
    """OVAR-1."""
    product = get_product(session, product_id)
    variant = ProductVariant(product_id=product.id, **data.model_dump())
    _save(session, variant)
    return variant_out(variant)


def update_variant(session: Session, variant_id: UUID, data: VariantUpdate) -> OwnerVariantOut:
    """OVAR-2: partial update with the same rules as OVAR-1."""
    variant = _get(session, variant_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(variant, field, value)
    _save(session, variant)
    return variant_out(variant)


def delete_variant(session: Session, variant_id: UUID) -> None:
    """OVAR-3: cart items referencing the variant cascade in the database (Phase 3 table)."""
    session.delete(_get(session, variant_id))
    session.commit()
