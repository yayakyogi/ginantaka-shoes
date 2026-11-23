"""Owner brands and logos (OBRD-1 … OBRD-7, ADR 0004)."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.core.db import violated_constraint
from app.core.errors import AppError
from app.core.slugs import unique_slug
from app.models import Brand, Product
from app.schemas.catalog import OwnerBrandOut, UploadUrlResponse
from app.services.storage import (
    BRAND_LOGO_MAX_BYTES,
    UPLOAD_URL_TTL_SECONDS,
    StorageService,
    delete_objects_quietly,
    invalid_object_key,
    is_valid_object_key,
    new_object_key,
    validate_image_upload,
)

_NAME_INDEX = "uq_brands_lower_name"


def _not_found() -> AppError:
    return AppError(404, "BRAND_NOT_FOUND", "Brand not found.")


def _name_taken() -> AppError:
    return AppError(409, "BRAND_NAME_TAKEN", "A brand with this name already exists.")


def _logo_prefix(brand_id: UUID) -> str:
    return f"brands/{brand_id}/"


def _product_count(session: Session, brand_id: UUID) -> int:
    return session.exec(
        select(func.count()).select_from(Product).where(Product.brand_id == brand_id)
    ).one()


def _out(brand: Brand, product_count: int, storage: StorageService) -> OwnerBrandOut:
    return OwnerBrandOut(
        id=brand.id,
        name=brand.name,
        slug=brand.slug,
        logo_url=storage.public_url(brand.logo_key) if brand.logo_key else None,
        product_count=product_count,
    )


def _get(session: Session, brand_id: UUID, *, for_update: bool = False) -> Brand:
    statement = select(Brand).where(Brand.id == brand_id)
    if for_update:
        statement = statement.with_for_update()
    brand = session.exec(statement).first()
    if brand is None:
        raise _not_found()
    return brand


def _save(session: Session, brand: Brand, name: str) -> None:
    """Set name and slug, enforce the case-insensitive unique name, and commit."""
    clash = session.exec(
        select(Brand.id)
        .where(func.lower(Brand.name) == func.lower(name))
        .where(col(Brand.id) != brand.id)
    ).first()
    if clash is not None:
        raise _name_taken()

    # Compute the slug before touching the row: the query would autoflush a half-updated row.
    slug = unique_slug(session, Brand, name, fallback="brand", exclude_id=brand.id)
    brand.name, brand.slug = name, slug
    session.add(brand)
    try:
        session.commit()
    except IntegrityError as exc:  # concurrent create/rename with the same name
        session.rollback()
        if violated_constraint(exc) == _NAME_INDEX:
            raise _name_taken() from exc
        raise


def list_brands(session: Session, storage: StorageService) -> list[OwnerBrandOut]:
    """OBRD-1: every brand with logo URL and product count, sorted by name."""
    rows = session.exec(
        select(Brand, func.count(col(Product.id)))
        .outerjoin(Product, col(Product.brand_id) == Brand.id)
        .group_by(col(Brand.id))
        .order_by(func.lower(Brand.name), col(Brand.name))
    ).all()
    return [_out(brand, count, storage) for brand, count in rows]


def create_brand(session: Session, storage: StorageService, *, name: str) -> OwnerBrandOut:
    """OBRD-2."""
    brand = Brand(name=name, slug="")
    _save(session, brand, name)
    return _out(brand, 0, storage)


def update_brand(
    session: Session, storage: StorageService, brand_id: UUID, *, name: str
) -> OwnerBrandOut:
    """OBRD-3: rename; the slug regenerates."""
    brand = _get(session, brand_id)
    _save(session, brand, name)
    return _out(brand, _product_count(session, brand.id), storage)


def delete_brand(session: Session, storage: StorageService, brand_id: UUID) -> None:
    """OBRD-4: refused while any product uses the brand; the logo object is deleted after."""
    brand = _get(session, brand_id)
    in_use = AppError(409, "BRAND_IN_USE", "This brand still has products.")
    if _product_count(session, brand.id) > 0:
        raise in_use
    logo_key = brand.logo_key
    session.delete(brand)
    try:
        session.commit()
    except IntegrityError as exc:  # a product was added concurrently (FK is RESTRICT)
        session.rollback()
        raise in_use from exc
    if logo_key:
        delete_objects_quietly(storage, [logo_key])


def create_logo_upload_url(
    session: Session, storage: StorageService, brand_id: UUID, *, content_type: str, size_bytes: int
) -> UploadUrlResponse:
    """OBRD-5: presigned PUT URL for a new logo (max 2 MB)."""
    brand = _get(session, brand_id)
    extension = validate_image_upload(content_type, size_bytes, max_bytes=BRAND_LOGO_MAX_BYTES)
    key = new_object_key(_logo_prefix(brand.id), extension)
    normalized_type = content_type.strip().lower()
    return UploadUrlResponse(
        upload_url=storage.presigned_put_url(key, normalized_type, UPLOAD_URL_TTL_SECONDS),
        object_key=key,
        expires_in=UPLOAD_URL_TTL_SECONDS,
    )


def set_logo(
    session: Session, storage: StorageService, brand_id: UUID, *, object_key: str
) -> OwnerBrandOut:
    """OBRD-6: attach an uploaded logo; the previous logo object is deleted after commit."""
    brand = _get(session, brand_id, for_update=True)
    if not is_valid_object_key(object_key, _logo_prefix(brand.id)):
        raise invalid_object_key()
    if not storage.object_exists(object_key):
        raise invalid_object_key()

    old_key = brand.logo_key
    brand.logo_key = object_key
    session.add(brand)
    session.commit()
    if old_key and old_key != object_key:
        delete_objects_quietly(storage, [old_key])
    return _out(brand, _product_count(session, brand.id), storage)


def delete_logo(session: Session, storage: StorageService, brand_id: UUID) -> None:
    """OBRD-7: clear the logo; the object is deleted after commit."""
    brand = _get(session, brand_id, for_update=True)
    old_key = brand.logo_key
    if old_key is None:
        return
    brand.logo_key = None
    session.add(brand)
    session.commit()
    delete_objects_quietly(storage, [old_key])
