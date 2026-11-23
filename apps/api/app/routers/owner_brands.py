from uuid import UUID

from fastapi import status

from app.core.errors import error_responses
from app.routers.owner_common import SessionDep, StorageDep, owner_router
from app.schemas.catalog import (
    BrandRequest,
    ObjectKeyRequest,
    OwnerBrandOut,
    UploadUrlRequest,
    UploadUrlResponse,
)
from app.services import brands as service

router = owner_router("owner-brands")

_NOT_FOUND = (404, "BRAND_NOT_FOUND")


@router.get("/brands")
def list_brands(session: SessionDep, storage: StorageDep) -> list[OwnerBrandOut]:
    """OBRD-1: all brands with logo URLs and product counts, sorted by name."""
    return service.list_brands(session, storage)


@router.post(
    "/brands",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses((409, "BRAND_NAME_TAKEN")),
)
def create_brand(body: BrandRequest, session: SessionDep, storage: StorageDep) -> OwnerBrandOut:
    """OBRD-2: create a brand."""
    return service.create_brand(session, storage, name=body.name)


@router.patch("/brands/{id}", responses=error_responses(_NOT_FOUND, (409, "BRAND_NAME_TAKEN")))
def update_brand(
    id: UUID, body: BrandRequest, session: SessionDep, storage: StorageDep
) -> OwnerBrandOut:
    """OBRD-3: rename a brand; the slug regenerates."""
    return service.update_brand(session, storage, id, name=body.name)


@router.delete(
    "/brands/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(_NOT_FOUND, (409, "BRAND_IN_USE")),
)
def delete_brand(id: UUID, session: SessionDep, storage: StorageDep) -> None:
    """OBRD-4: delete a brand that has no products, and its logo object."""
    service.delete_brand(session, storage, id)


@router.post(
    "/brands/{id}/logo/upload-url",
    responses=error_responses(
        _NOT_FOUND, (422, "UNSUPPORTED_IMAGE_TYPE"), (422, "IMAGE_TOO_LARGE")
    ),
)
def create_logo_upload_url(
    id: UUID, body: UploadUrlRequest, session: SessionDep, storage: StorageDep
) -> UploadUrlResponse:
    """OBRD-5: presigned PUT URL for a logo upload (JPEG/PNG/WebP, max 2 MB)."""
    return service.create_logo_upload_url(
        session, storage, id, content_type=body.content_type, size_bytes=body.size_bytes
    )


@router.put("/brands/{id}/logo", responses=error_responses(_NOT_FOUND, (422, "INVALID_OBJECT_KEY")))
def set_logo(
    id: UUID, body: ObjectKeyRequest, session: SessionDep, storage: StorageDep
) -> OwnerBrandOut:
    """OBRD-6: attach an uploaded logo, replacing (and deleting) the previous one."""
    return service.set_logo(session, storage, id, object_key=body.object_key)


@router.delete(
    "/brands/{id}/logo",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(_NOT_FOUND),
)
def delete_logo(id: UUID, session: SessionDep, storage: StorageDep) -> None:
    """OBRD-7: remove the logo and delete its object."""
    service.delete_logo(session, storage, id)
