"""Owner products (OPRD-1 … OPRD-5)."""

from typing import Any
from uuid import UUID

from sqlalchemy import Select
from sqlmodel import Session, col, func, select

from app.core.errors import AppError
from app.core.slugs import unique_slug
from app.models import Brand, Category, Product, ProductImage, ProductVariant
from app.schemas.catalog import (
    BrandRef,
    CategoryRef,
    ImageOut,
    OwnerProductDetail,
    OwnerProductListItem,
    OwnerProductPage,
    OwnerVariantOut,
    ProductCreate,
    ProductUpdate,
)
from app.services.storage import StorageService, delete_objects_quietly


def product_not_found() -> AppError:
    return AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")


def get_product(session: Session, product_id: UUID, *, for_update: bool = False) -> Product:
    statement = select(Product).where(Product.id == product_id)
    if for_update:
        statement = statement.with_for_update()
    product = session.exec(statement).first()
    if product is None:
        raise product_not_found()
    return product


def image_out(image: ProductImage, storage: StorageService) -> ImageOut:
    return ImageOut(
        id=image.id,
        url=storage.public_url(image.object_key),
        position=image.position,
        is_default=image.is_default,
    )


def variant_out(variant: ProductVariant) -> OwnerVariantOut:
    return OwnerVariantOut(
        id=variant.id,
        size_eu=variant.size_eu,
        color=variant.color,
        sku=variant.sku,
        stock=variant.stock,
    )


def _list_item(
    product: Product,
    category: Category,
    brand: Brand,
    *,
    variant_count: int,
    total_stock: int,
    default_image_key: str | None,
    storage: StorageService,
) -> dict[str, Any]:
    return {
        "id": product.id,
        "name": product.name,
        "slug": product.slug,
        "price_idr": product.price_idr,
        "category": CategoryRef(id=category.id, name=category.name, slug=category.slug),
        "brand": BrandRef(id=brand.id, name=brand.name, slug=brand.slug),
        "default_image_url": storage.public_url(default_image_key) if default_image_key else None,
        # stock is never negative, so a positive total means some variant has stock.
        "in_stock": total_stock > 0,
        "is_active": product.is_active,
        "variant_count": variant_count,
        "total_stock": total_stock,
    }


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filtered(
    statement: Select[Any],
    *,
    q: str | None,
    category: str | None,
    brand: str | None,
    is_active: bool | None,
) -> Select[Any]:
    """Apply OPRD-1 filters. `statement` must already join Category and Brand."""
    if q:
        statement = statement.where(col(Product.name).ilike(f"%{_escape_like(q)}%", escape="\\"))
    if category is not None:
        statement = statement.where(Category.slug == category)
    if brand is not None:
        statement = statement.where(Brand.slug == brand)
    if is_active is not None:
        statement = statement.where(Product.is_active == is_active)
    return statement


def list_products(
    session: Session,
    storage: StorageService,
    *,
    q: str | None,
    category: str | None,
    brand: str | None,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> OwnerProductPage:
    """OPRD-1: paginated, includes inactive, newest first (created_at desc, id desc)."""
    variant_stats = (
        select(
            col(ProductVariant.product_id).label("product_id"),
            func.count().label("variant_count"),
            func.sum(ProductVariant.stock).label("total_stock"),
        )
        .group_by(col(ProductVariant.product_id))
        .subquery()
    )
    default_image = (
        select(col(ProductImage.product_id).label("product_id"), ProductImage.object_key)
        .where(col(ProductImage.is_default))
        .subquery()
    )
    filters = {"q": q, "category": category, "brand": brand, "is_active": is_active}

    rows_statement = _filtered(
        select(
            Product,
            Category,
            Brand,
            func.coalesce(variant_stats.c.variant_count, 0),
            func.coalesce(variant_stats.c.total_stock, 0),
            default_image.c.object_key,
        )
        .join(Category, col(Category.id) == Product.category_id)
        .join(Brand, col(Brand.id) == Product.brand_id)
        .outerjoin(variant_stats, variant_stats.c.product_id == Product.id)
        .outerjoin(default_image, default_image.c.product_id == Product.id),
        **filters,
    )
    rows = session.exec(
        rows_statement.order_by(col(Product.created_at).desc(), col(Product.id).desc())
        .limit(limit)
        .offset(offset)
    ).all()

    total = session.exec(
        _filtered(
            select(func.count())
            .select_from(Product)
            .join(Category, col(Category.id) == Product.category_id)
            .join(Brand, col(Brand.id) == Product.brand_id),
            **filters,
        )
    ).one()

    items = [
        OwnerProductListItem(
            **_list_item(
                product,
                category_row,
                brand_row,
                variant_count=variant_count,
                total_stock=total_stock,
                default_image_key=default_key,
                storage=storage,
            )
        )
        for product, category_row, brand_row, variant_count, total_stock, default_key in rows
    ]
    return OwnerProductPage(items=items, total=total, limit=limit, offset=offset)


def product_detail(
    session: Session, storage: StorageService, product: Product
) -> OwnerProductDetail:
    category = session.get(Category, product.category_id)
    brand = session.get(Brand, product.brand_id)
    assert category is not None and brand is not None  # FKs are NOT NULL, ON DELETE RESTRICT
    variants = session.exec(
        select(ProductVariant)
        .where(ProductVariant.product_id == product.id)
        .order_by(col(ProductVariant.size_eu), col(ProductVariant.color))
    ).all()
    images = session.exec(
        select(ProductImage)
        .where(ProductImage.product_id == product.id)
        .order_by(col(ProductImage.position))
    ).all()
    default_key = next((image.object_key for image in images if image.is_default), None)

    return OwnerProductDetail(
        **_list_item(
            product,
            category,
            brand,
            variant_count=len(variants),
            total_stock=sum(variant.stock for variant in variants),
            default_image_key=default_key,
            storage=storage,
        ),
        description=product.description,
        images=[image_out(image, storage) for image in images],
        variants=[variant_out(variant) for variant in variants],
    )


def get_product_detail(
    session: Session, storage: StorageService, product_id: UUID
) -> OwnerProductDetail:
    """OPRD-3: full detail, including inactive products."""
    return product_detail(session, storage, get_product(session, product_id))


def _check_references(session: Session, *, category_id: UUID | None, brand_id: UUID | None) -> None:
    if category_id is not None and session.get(Category, category_id) is None:
        raise AppError(422, "CATEGORY_NOT_FOUND", "Category not found.")
    if brand_id is not None and session.get(Brand, brand_id) is None:
        raise AppError(422, "BRAND_NOT_FOUND", "Brand not found.")


def create_product(
    session: Session, storage: StorageService, data: ProductCreate
) -> OwnerProductDetail:
    """OPRD-2."""
    _check_references(session, category_id=data.category_id, brand_id=data.brand_id)
    product = Product(
        **data.model_dump(),
        slug=unique_slug(session, Product, data.name, fallback="product"),
    )
    session.add(product)
    session.commit()
    return product_detail(session, storage, product)


def update_product(
    session: Session, storage: StorageService, product_id: UUID, data: ProductUpdate
) -> OwnerProductDetail:
    """OPRD-4: partial update; a new name regenerates the slug."""
    product = get_product(session, product_id)
    changes = data.model_dump(exclude_unset=True)
    _check_references(
        session, category_id=changes.get("category_id"), brand_id=changes.get("brand_id")
    )
    if "name" in changes:
        changes["slug"] = unique_slug(
            session, Product, changes["name"], fallback="product", exclude_id=product.id
        )
    for field, value in changes.items():
        setattr(product, field, value)
    session.add(product)
    session.commit()
    return product_detail(session, storage, product)


def delete_product(session: Session, storage: StorageService, product_id: UUID) -> None:
    """OPRD-5: hard delete. Variants and images cascade in the database (cart items will
    too, once that table exists); image objects are deleted after commit."""
    product = get_product(session, product_id, for_update=True)
    image_keys = session.exec(
        select(ProductImage.object_key).where(ProductImage.product_id == product.id)
    ).all()
    session.delete(product)
    session.commit()
    delete_objects_quietly(storage, image_keys)
