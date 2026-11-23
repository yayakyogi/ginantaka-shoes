from typing import Annotated
from uuid import UUID

from fastapi import Query, status

from app.core.errors import error_responses
from app.routers.owner_common import SessionDep, StorageDep, owner_router
from app.schemas.catalog import (
    OwnerProductDetail,
    OwnerProductPage,
    OwnerVariantOut,
    ProductCreate,
    ProductUpdate,
    VariantCreate,
    VariantUpdate,
)
from app.services import products as service
from app.services import variants as variant_service

router = owner_router("owner-products")

_NOT_FOUND = (404, "PRODUCT_NOT_FOUND")
_BAD_REFERENCE = ((422, "CATEGORY_NOT_FOUND"), (422, "BRAND_NOT_FOUND"))
_VARIANT_CONFLICTS = ((409, "VARIANT_EXISTS"), (409, "SKU_TAKEN"))


@router.get("/products")
def list_products(
    session: SessionDep,
    storage: StorageDep,
    q: str | None = None,
    category: Annotated[str | None, Query(description="Category slug")] = None,
    brand: Annotated[str | None, Query(description="Brand slug")] = None,
    is_active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OwnerProductPage:
    """OPRD-1: paginated products, including inactive, newest first."""
    return service.list_products(
        session,
        storage,
        q=q,
        category=category,
        brand=brand,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/products", status_code=status.HTTP_201_CREATED, responses=error_responses(*_BAD_REFERENCE)
)
def create_product(
    body: ProductCreate, session: SessionDep, storage: StorageDep
) -> OwnerProductDetail:
    """OPRD-2: create a product (inactive unless `is_active` is true)."""
    return service.create_product(session, storage, body)


@router.get("/products/{id}", responses=error_responses(_NOT_FOUND))
def get_product(id: UUID, session: SessionDep, storage: StorageDep) -> OwnerProductDetail:
    """OPRD-3: full product detail with images and variants, including inactive."""
    return service.get_product_detail(session, storage, id)


@router.patch("/products/{id}", responses=error_responses(_NOT_FOUND, *_BAD_REFERENCE))
def update_product(
    id: UUID, body: ProductUpdate, session: SessionDep, storage: StorageDep
) -> OwnerProductDetail:
    """OPRD-4: partial update; changing the name regenerates the slug."""
    return service.update_product(session, storage, id, body)


@router.delete(
    "/products/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(_NOT_FOUND),
)
def delete_product(id: UUID, session: SessionDep, storage: StorageDep) -> None:
    """OPRD-5: hard delete with variants and images; image objects are deleted."""
    service.delete_product(session, storage, id)


@router.post(
    "/products/{id}/variants",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(_NOT_FOUND, *_VARIANT_CONFLICTS),
)
def create_variant(id: UUID, body: VariantCreate, session: SessionDep) -> OwnerVariantOut:
    """OVAR-1: add a size/color variant with SKU and stock."""
    return variant_service.create_variant(session, id, body)


@router.patch(
    "/variants/{variant_id}",
    responses=error_responses((404, "VARIANT_NOT_FOUND"), *_VARIANT_CONFLICTS),
)
def update_variant(variant_id: UUID, body: VariantUpdate, session: SessionDep) -> OwnerVariantOut:
    """OVAR-2: partial update of a variant."""
    return variant_service.update_variant(session, variant_id, body)


@router.delete(
    "/variants/{variant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses((404, "VARIANT_NOT_FOUND")),
)
def delete_variant(variant_id: UUID, session: SessionDep) -> None:
    """OVAR-3: delete a variant."""
    variant_service.delete_variant(session, variant_id)
