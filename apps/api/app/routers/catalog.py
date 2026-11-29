from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.core.db import get_session
from app.core.errors import COMMON_RESPONSES, error_responses
from app.schemas.catalog import CategoryRef
from app.schemas.public_catalog import PublicBrand, PublicProductDetail, PublicProductPage
from app.services import catalog as service
from app.services.storage import StorageService, get_storage_service

router = APIRouter(tags=["catalog"], responses=COMMON_RESPONSES)

SessionDep = Annotated[Session, Depends(get_session)]
StorageDep = Annotated[StorageService, Depends(get_storage_service)]


@router.get("/categories")
def list_categories(session: SessionDep) -> list[CategoryRef]:
    """CAT-1: list public categories by name."""
    return service.list_categories(session)


@router.get("/brands")
def list_brands(session: SessionDep, storage: StorageDep) -> list[PublicBrand]:
    """CAT-2: list public brands by name."""
    return service.list_brands(session, storage)


@router.get("/products")
def list_products(
    session: SessionDep,
    storage: StorageDep,
    q: str | None = None,
    category: Annotated[str | None, Query(description="Category slug")] = None,
    brand: Annotated[str | None, Query(description="Brand slug")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PublicProductPage:
    """CAT-3: search and browse active products."""
    return service.list_products(
        session, storage, q=q, category=category, brand=brand, limit=limit, offset=offset
    )


@router.get("/products/{slug}", responses=error_responses((404, "PRODUCT_NOT_FOUND")))
def get_product(slug: str, session: SessionDep, storage: StorageDep) -> PublicProductDetail:
    """CAT-4: look up an active product by slug."""
    return service.get_product(session, storage, slug)
