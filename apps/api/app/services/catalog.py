"""Public catalog queries (CAT-1 through CAT-4)."""

from sqlalchemy import and_
from sqlmodel import Session, col, func, select
from sqlmodel.sql.expression import Select

from app.models import Brand, Category, Product, ProductImage, ProductVariant
from app.schemas.catalog import BrandRef, CategoryRef
from app.schemas.public_catalog import (
    PublicBrand,
    PublicProductDetail,
    PublicProductItem,
    PublicProductPage,
    PublicVariant,
)
from app.services.products import image_out, product_not_found
from app.services.storage import StorageService


def list_categories(session: Session) -> list[CategoryRef]:
    rows = session.exec(select(Category).order_by(func.lower(Category.name), col(Category.name)))
    return [CategoryRef.model_validate(row, from_attributes=True) for row in rows]


def list_brands(session: Session, storage: StorageService) -> list[PublicBrand]:
    rows = session.exec(select(Brand).order_by(func.lower(Brand.name), col(Brand.name)))
    return [
        PublicBrand(
            id=row.id,
            name=row.name,
            slug=row.slug,
            logo_url=storage.public_url(row.logo_key) if row.logo_key else None,
        )
        for row in rows
    ]


def _active_products() -> Select[tuple[Product, Brand, Category, str | None, bool]]:
    in_stock = (
        select(ProductVariant.id)
        .where(ProductVariant.product_id == Product.id, col(ProductVariant.stock) > 0)
        .exists()
    )
    return (
        select(Product, Brand, Category, ProductImage.object_key, in_stock)
        .select_from(Product)
        .join(Brand, col(Brand.id) == Product.brand_id)
        .join(Category, col(Category.id) == Product.category_id)
        .outerjoin(
            ProductImage,
            and_(ProductImage.product_id == Product.id, col(ProductImage.is_default)),
        )
        .where(col(Product.is_active))
    )


def _item(
    product: Product,
    brand: Brand,
    category: Category,
    default_key: str | None,
    in_stock: bool,
    storage: StorageService,
) -> PublicProductItem:
    return PublicProductItem(
        id=product.id,
        name=product.name,
        slug=product.slug,
        price_idr=product.price_idr,
        brand=BrandRef.model_validate(brand, from_attributes=True),
        category=CategoryRef.model_validate(category, from_attributes=True),
        default_image_url=storage.public_url(default_key) if default_key else None,
        in_stock=in_stock,
    )


def list_products(
    session: Session,
    storage: StorageService,
    *,
    q: str | None,
    category: str | None,
    brand: str | None,
    limit: int,
    offset: int,
) -> PublicProductPage:
    statement = _active_products()
    if q:
        statement = statement.where(col(Product.name).icontains(q, autoescape=True))
    if category is not None:
        statement = statement.where(Category.slug == category)
    if brand is not None:
        statement = statement.where(Brand.slug == brand)

    matching_ids = statement.with_only_columns(col(Product.id), maintain_column_froms=True)
    total = session.exec(select(func.count()).select_from(matching_ids.subquery())).one()
    rows = session.exec(
        statement.order_by(col(Product.created_at).desc(), col(Product.id).desc())
        .offset(offset)
        .limit(limit)
    )
    items = [_item(*row, storage) for row in rows]
    return PublicProductPage(items=items, total=total, limit=limit, offset=offset)


def get_product(session: Session, storage: StorageService, slug: str) -> PublicProductDetail:
    row = session.exec(_active_products().where(Product.slug == slug)).one_or_none()
    if row is None:
        raise product_not_found()

    product = row[0]
    images = session.exec(
        select(ProductImage)
        .where(ProductImage.product_id == product.id)
        .order_by(col(ProductImage.position))
    )
    variants = session.exec(
        select(ProductVariant)
        .where(ProductVariant.product_id == product.id)
        .order_by(col(ProductVariant.size_eu), col(ProductVariant.color))
    )
    return PublicProductDetail(
        **_item(*row, storage).model_dump(),
        description=product.description,
        images=[image_out(image, storage) for image in images],
        variants=[
            PublicVariant.model_validate(variant, from_attributes=True) for variant in variants
        ],
    )
