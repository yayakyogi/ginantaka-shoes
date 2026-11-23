"""StorageService (ADR 0004): upload validation helpers and the R2 implementation.

The R2 implementation is exercised offline: presigning needs no network, and HEAD/DELETE
use botocore's Stubber. No test talks to R2.
"""

from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from botocore.stub import Stubber

from app.core.errors import AppError
from app.services.storage import (
    R2StorageService,
    is_valid_object_key,
    new_object_key,
    validate_image_upload,
)

MB = 1024 * 1024


@pytest.fixture
def r2() -> R2StorageService:
    return R2StorageService(
        account_id="acc123",
        access_key_id="AKIAEXAMPLE",
        secret_access_key="secret-example",
        bucket="ginantaka-shoes-test",
        public_base_url="https://cdn.example.com/",
    )


@pytest.mark.parametrize(
    ("content_type", "ext"),
    [("image/jpeg", "jpg"), ("image/png", "png"), ("image/webp", "webp"), ("IMAGE/PNG", "png")],
)
def test_validate_image_upload_accepts_allowed_types(content_type: str, ext: str) -> None:
    """OIMG-1, OBRD-5: jpeg, png, and webp are accepted and map to a file extension."""
    assert validate_image_upload(content_type, 1000, max_bytes=5 * MB) == ext


@pytest.mark.parametrize("content_type", ["image/svg+xml", "image/gif", "text/html", ""])
def test_validate_image_upload_rejects_other_types(content_type: str) -> None:
    """OIMG-1, OBRD-5: SVG and every other type → 422 UNSUPPORTED_IMAGE_TYPE."""
    with pytest.raises(AppError) as exc_info:
        validate_image_upload(content_type, 1000, max_bytes=5 * MB)
    assert (exc_info.value.status_code, exc_info.value.code) == (422, "UNSUPPORTED_IMAGE_TYPE")


def test_validate_image_upload_rejects_oversized_files() -> None:
    """OIMG-1, OBRD-5: size over the limit → 422 IMAGE_TOO_LARGE; exactly the limit is fine."""
    assert validate_image_upload("image/jpeg", 2 * MB, max_bytes=2 * MB) == "jpg"
    with pytest.raises(AppError) as exc_info:
        validate_image_upload("image/jpeg", 2 * MB + 1, max_bytes=2 * MB)
    assert (exc_info.value.status_code, exc_info.value.code) == (422, "IMAGE_TOO_LARGE")


def test_object_keys_follow_the_prefix_pattern() -> None:
    """OIMG-2, OBRD-6: keys are `{prefix}{uuid}.{ext}` and validate only under that prefix."""
    owner_id = uuid4()
    key = new_object_key(f"products/{owner_id}/", "webp")

    assert key.startswith(f"products/{owner_id}/") and key.endswith(".webp")
    assert is_valid_object_key(key, f"products/{owner_id}/")
    assert not is_valid_object_key(key, f"products/{uuid4()}/")
    assert not is_valid_object_key(f"products/{owner_id}/../brands/x.jpg", f"products/{owner_id}/")
    assert not is_valid_object_key(f"products/{owner_id}/{uuid4()}.svg", f"products/{owner_id}/")
    assert not is_valid_object_key(f"products/{owner_id}/", f"products/{owner_id}/")


def test_r2_presigned_put_url_is_signed_for_bucket_key_and_type(r2: R2StorageService) -> None:
    """ADR 0004: presigned PUT URL targets the R2 endpoint and expires as requested."""
    url = r2.presigned_put_url("products/abc/x.jpg", "image/jpeg", 300)

    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    assert parsed.netloc == "acc123.r2.cloudflarestorage.com"
    assert parsed.path == "/ginantaka-shoes-test/products/abc/x.jpg"
    assert query["X-Amz-Expires"] == ["300"]
    assert "content-type" in query["X-Amz-SignedHeaders"][0]


def test_r2_object_exists_uses_head(r2: R2StorageService) -> None:
    """ADR 0004: object existence is checked with HEAD; a 404 means missing."""
    with Stubber(r2.client) as stubber:
        stubber.add_response(
            "head_object", {}, {"Bucket": "ginantaka-shoes-test", "Key": "brands/a/1.png"}
        )
        stubber.add_client_error("head_object", http_status_code=404, service_error_code="404")

        assert r2.object_exists("brands/a/1.png") is True
        assert r2.object_exists("brands/a/missing.png") is False


def test_r2_object_exists_raises_on_other_errors(r2: R2StorageService) -> None:
    """ADR 0004: errors other than 404 (e.g. bad credentials) are not reported as 'missing'."""
    with Stubber(r2.client) as stubber:
        stubber.add_client_error("head_object", http_status_code=403, service_error_code="403")
        with pytest.raises(Exception, match="403"):
            r2.object_exists("brands/a/1.png")


def test_r2_delete_object(r2: R2StorageService) -> None:
    """ADR 0004: delete calls DeleteObject on the bucket."""
    with Stubber(r2.client) as stubber:
        stubber.add_response(
            "delete_object", {}, {"Bucket": "ginantaka-shoes-test", "Key": "brands/a/1.png"}
        )
        r2.delete_object("brands/a/1.png")
        stubber.assert_no_pending_responses()


def test_r2_public_url_joins_base_and_key(r2: R2StorageService) -> None:
    """ADR 0004 / data-model: URLs are `{PUBLIC_ASSET_BASE_URL}/{object_key}`."""
    assert r2.public_url("brands/a/1.png") == "https://cdn.example.com/brands/a/1.png"
