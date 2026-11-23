"""Object storage for images (ADR 0004): Cloudflare R2 via its S3-compatible API.

Clients upload directly to R2 with a presigned PUT URL; the API only signs URLs, checks
that uploaded objects exist, and deletes them. The database stores object keys, never URLs.
"""

import logging
import re
from collections.abc import Iterable
from functools import lru_cache
from typing import Protocol
from uuid import uuid4

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

MB = 1024 * 1024
PRODUCT_IMAGE_MAX_BYTES = 5 * MB
BRAND_LOGO_MAX_BYTES = 2 * MB
UPLOAD_URL_TTL_SECONDS = 300

# SVG is deliberately absent: it can carry scripts.
ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
_KEY_FILENAME = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(?:jpg|png|webp)"


class StorageService(Protocol):
    def presigned_put_url(self, key: str, content_type: str, expires_in: int) -> str: ...

    def object_exists(self, key: str) -> bool: ...

    def delete_object(self, key: str) -> None: ...

    def public_url(self, key: str) -> str: ...


class R2StorageService:
    def __init__(
        self,
        *,
        account_id: str,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
        public_base_url: str,
    ) -> None:
        self.bucket = bucket
        self.public_base_url = public_base_url.rstrip("/")
        self.client: BaseClient = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def presigned_put_url(self, key: str, content_type: str, expires_in: int) -> str:
        """The uploader must send the same Content-Type header; it is part of the signature."""
        url: str = self.client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expires_in,
            HttpMethod="PUT",
        )
        return url

    def object_exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                return False
            raise
        return True

    def delete_object(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def public_url(self, key: str) -> str:
        return f"{self.public_base_url}/{key}"


@lru_cache
def get_storage_service() -> StorageService:
    """FastAPI dependency. Tests override it with an in-memory fake."""
    settings = get_settings()
    required = {
        "R2_ACCOUNT_ID": settings.r2_account_id,
        "R2_ACCESS_KEY_ID": settings.r2_access_key_id,
        "R2_SECRET_ACCESS_KEY": settings.r2_secret_access_key,
        "R2_BUCKET": settings.r2_bucket,
        "PUBLIC_ASSET_BASE_URL": settings.public_asset_base_url,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(f"Object storage is not configured; set {', '.join(missing)}")
    return R2StorageService(
        account_id=settings.r2_account_id,
        access_key_id=settings.r2_access_key_id,
        secret_access_key=settings.r2_secret_access_key,
        bucket=settings.r2_bucket,
        public_base_url=settings.public_asset_base_url,
    )


# --- Upload rules shared by product images and brand logos ---------------------------


def validate_image_upload(content_type: str, size_bytes: int, *, max_bytes: int) -> str:
    """Return the file extension for an allowed upload, else raise the 422 for it."""
    extension = ALLOWED_IMAGE_TYPES.get(content_type.strip().lower())
    if extension is None:
        raise AppError(
            422, "UNSUPPORTED_IMAGE_TYPE", "Only JPEG, PNG, and WebP images are allowed."
        )
    if size_bytes > max_bytes:
        raise AppError(422, "IMAGE_TOO_LARGE", f"Image must be at most {max_bytes // MB} MB.")
    return extension


def new_object_key(prefix: str, extension: str) -> str:
    """`{prefix}{uuid4}.{ext}`, e.g. `products/{product_id}/{uuid}.jpg` (ADR 0004)."""
    return f"{prefix}{uuid4()}.{extension}"


def is_valid_object_key(key: str, prefix: str) -> bool:
    """True only for keys shaped like `new_object_key(prefix, ...)` output.

    Stricter than a prefix check: rejects `..`, nested paths, and other extensions.
    """
    return re.fullmatch(re.escape(prefix) + _KEY_FILENAME, key) is not None


def delete_objects_quietly(storage: StorageService, keys: Iterable[str]) -> None:
    """Delete objects after a DB commit. Failures are logged, not raised (ADR 0004)."""
    for key in keys:
        try:
            storage.delete_object(key)
        except Exception:
            logger.warning("Failed to delete storage object %s", key, exc_info=True)


def invalid_object_key() -> AppError:
    return AppError(
        422, "INVALID_OBJECT_KEY", "The object key is not a valid upload for this resource."
    )
