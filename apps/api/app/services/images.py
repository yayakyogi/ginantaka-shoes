"""Product image rules (OIMG-1 … OIMG-5, docs/data-model.md → product_images).

1. Max 5 images per product.
2. The first image saved becomes the default.
3. Setting a new default unsets the old one in the same transaction.
4. Deleting the default promotes the remaining image with the lowest position.
5. Deleting any image re-numbers positions to stay contiguous (0..n-1).

Every mutation locks the product row first, so concurrent requests for the same product
run one after another and cannot exceed the limit or break position order.
"""

from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from app.core.errors import AppError
from app.models import ProductImage
from app.schemas.catalog import ImageOut, UploadUrlResponse
from app.services.products import get_product, image_out
from app.services.storage import (
    PRODUCT_IMAGE_MAX_BYTES,
    UPLOAD_URL_TTL_SECONDS,
    StorageService,
    delete_objects_quietly,
    invalid_object_key,
    is_valid_object_key,
    new_object_key,
    validate_image_upload,
)

MAX_IMAGES_PER_PRODUCT = 5


def _prefix(product_id: UUID) -> str:
    return f"products/{product_id}/"


def _images(session: Session, product_id: UUID) -> Sequence[ProductImage]:
    return session.exec(
        select(ProductImage)
        .where(ProductImage.product_id == product_id)
        .order_by(col(ProductImage.position))
    ).all()


def _check_limit(images: Sequence[ProductImage]) -> None:
    if len(images) >= MAX_IMAGES_PER_PRODUCT:
        raise AppError(
            409,
            "IMAGE_LIMIT_REACHED",
            f"A product can have at most {MAX_IMAGES_PER_PRODUCT} images.",
        )


def _find(images: Sequence[ProductImage], image_id: UUID) -> ProductImage:
    for image in images:
        if image.id == image_id:
            return image
    raise AppError(404, "IMAGE_NOT_FOUND", "Image not found for this product.")


def _all_out(images: Sequence[ProductImage], storage: StorageService) -> list[ImageOut]:
    return [image_out(image, storage) for image in sorted(images, key=lambda i: i.position)]


def create_upload_url(
    session: Session,
    storage: StorageService,
    product_id: UUID,
    *,
    content_type: str,
    size_bytes: int,
) -> UploadUrlResponse:
    """OIMG-1: presigned PUT URL for a new product image (max 5 MB)."""
    product = get_product(session, product_id)
    extension = validate_image_upload(content_type, size_bytes, max_bytes=PRODUCT_IMAGE_MAX_BYTES)
    _check_limit(_images(session, product.id))
    key = new_object_key(_prefix(product.id), extension)
    normalized_type = content_type.strip().lower()
    return UploadUrlResponse(
        upload_url=storage.presigned_put_url(key, normalized_type, UPLOAD_URL_TTL_SECONDS),
        object_key=key,
        expires_in=UPLOAD_URL_TTL_SECONDS,
    )


def attach_image(
    session: Session, storage: StorageService, product_id: UUID, *, object_key: str
) -> ImageOut:
    """OIMG-2: append an uploaded image; the first one becomes the default."""
    product = get_product(session, product_id, for_update=True)
    images = _images(session, product.id)
    if not is_valid_object_key(object_key, _prefix(product.id)):
        raise invalid_object_key()
    if any(image.object_key == object_key for image in images):
        raise invalid_object_key()  # one object, one row: deleting a row deletes its object
    _check_limit(images)
    if not storage.object_exists(object_key):
        raise invalid_object_key()

    image = ProductImage(
        product_id=product.id,
        object_key=object_key,
        position=len(images),
        is_default=not images,
    )
    session.add(image)
    session.commit()
    return image_out(image, storage)


def set_default_image(
    session: Session, storage: StorageService, product_id: UUID, image_id: UUID
) -> list[ImageOut]:
    """OIMG-3: make one image the only default, in one transaction."""
    product = get_product(session, product_id, for_update=True)
    images = _images(session, product.id)
    target = _find(images, image_id)

    if not target.is_default:
        for image in images:
            if image.is_default:
                image.is_default = False
                session.add(image)
        # Unset first: the partial unique index is checked per statement.
        session.flush()
        target.is_default = True
        session.add(target)
        session.commit()
    return _all_out(images, storage)


def reorder_images(
    session: Session, storage: StorageService, product_id: UUID, image_ids: list[UUID]
) -> list[ImageOut]:
    """OIMG-4: rewrite positions in the given order. The default does not change."""
    product = get_product(session, product_id, for_update=True)
    images = _images(session, product.id)
    if len(image_ids) != len(images) or set(image_ids) != {image.id for image in images}:
        raise AppError(
            422, "INVALID_IMAGE_ORDER", "image_ids must list each of the product's images once."
        )

    by_id = {image.id: image for image in images}
    for position, image_id in enumerate(image_ids):
        by_id[image_id].position = position
        session.add(by_id[image_id])
    session.commit()
    return _all_out(images, storage)


def delete_image(
    session: Session, storage: StorageService, product_id: UUID, image_id: UUID
) -> None:
    """OIMG-5: delete, re-number, promote a new default if needed, then delete the object."""
    product = get_product(session, product_id, for_update=True)
    images = _images(session, product.id)
    target = _find(images, image_id)
    object_key, was_default = target.object_key, target.is_default

    session.delete(target)
    # Delete before promoting: the old default must be gone for the partial unique index.
    session.flush()
    remaining = [image for image in images if image.id != target.id]
    for position, image in enumerate(remaining):
        image.position = position
        if was_default and position == 0:
            image.is_default = True
        session.add(image)
    session.commit()
    delete_objects_quietly(storage, [object_key])
