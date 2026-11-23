from uuid import UUID

from fastapi import status

from app.core.errors import error_responses
from app.routers.owner_common import SessionDep, StorageDep, owner_router
from app.schemas.catalog import (
    ImageOrderRequest,
    ImageOut,
    ObjectKeyRequest,
    UploadUrlRequest,
    UploadUrlResponse,
)
from app.services import images as service

router = owner_router("owner-images")

_PRODUCT_NOT_FOUND = (404, "PRODUCT_NOT_FOUND")
_IMAGE_NOT_FOUND = (404, "IMAGE_NOT_FOUND")
_LIMIT = (409, "IMAGE_LIMIT_REACHED")


@router.post(
    "/products/{id}/images/upload-url",
    responses=error_responses(
        _PRODUCT_NOT_FOUND, _LIMIT, (422, "UNSUPPORTED_IMAGE_TYPE"), (422, "IMAGE_TOO_LARGE")
    ),
)
def create_upload_url(
    id: UUID, body: UploadUrlRequest, session: SessionDep, storage: StorageDep
) -> UploadUrlResponse:
    """OIMG-1: presigned PUT URL for a product image (JPEG/PNG/WebP, max 5 MB)."""
    return service.create_upload_url(
        session, storage, id, content_type=body.content_type, size_bytes=body.size_bytes
    )


@router.post(
    "/products/{id}/images",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(_PRODUCT_NOT_FOUND, _LIMIT, (422, "INVALID_OBJECT_KEY")),
)
def attach_image(
    id: UUID, body: ObjectKeyRequest, session: SessionDep, storage: StorageDep
) -> ImageOut:
    """OIMG-2: attach an uploaded image at the last position; the first becomes default."""
    return service.attach_image(session, storage, id, object_key=body.object_key)


@router.patch(
    "/products/{id}/images/order",
    responses=error_responses(_PRODUCT_NOT_FOUND, (422, "INVALID_IMAGE_ORDER")),
)
def reorder_images(
    id: UUID, body: ImageOrderRequest, session: SessionDep, storage: StorageDep
) -> list[ImageOut]:
    """OIMG-4: set the gallery order. Does not change the default."""
    return service.reorder_images(session, storage, id, body.image_ids)


@router.patch(
    "/products/{id}/images/{image_id}/default",
    responses=error_responses(_PRODUCT_NOT_FOUND, _IMAGE_NOT_FOUND),
)
def set_default_image(
    id: UUID, image_id: UUID, session: SessionDep, storage: StorageDep
) -> list[ImageOut]:
    """OIMG-3: make this image the only default. Returns all images by position."""
    return service.set_default_image(session, storage, id, image_id)


@router.delete(
    "/products/{id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(_PRODUCT_NOT_FOUND, _IMAGE_NOT_FOUND),
)
def delete_image(id: UUID, image_id: UUID, session: SessionDep, storage: StorageDep) -> None:
    """OIMG-5: delete an image; positions re-number and a new default is promoted if needed."""
    service.delete_image(session, storage, id, image_id)
