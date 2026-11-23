"""Owner product images: OIMG-1 … OIMG-5 and the product_images rules in docs/data-model.md.

401/403 tests live in test_owner_auth.py.
"""

import logging
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.models import Product, ProductImage
from tests.conftest import MakeImage, MakeProduct
from tests.fakes import FAKE_ASSET_BASE_URL, InMemoryStorageService

H = dict[str, str]
MB = 1024 * 1024


def _images(session: Session, product: Product) -> list[tuple[UUID, int, bool]]:
    """(id, position, is_default) for a product, by position, read fresh from the DB."""
    session.expire_all()
    rows = session.exec(
        select(ProductImage)
        .where(ProductImage.product_id == product.id)
        .order_by(col(ProductImage.position))
    ).all()
    return [(row.id, row.position, row.is_default) for row in rows]


def _key(product: Product, ext: str = "jpg") -> str:
    return f"products/{product.id}/{uuid4()}.{ext}"


def _url(image: ProductImage) -> str:
    return f"{FAKE_ASSET_BASE_URL}/{image.object_key}"


# --- Database rule: one default per product ------------------------------------------


def test_database_rejects_two_default_images_for_one_product(
    session: Session, make_product: MakeProduct, make_image: MakeImage
) -> None:
    """OIMG-3 (data-model uq_product_images_one_default): the DB rejects a second default."""
    product = make_product()
    make_image(product, position=0, is_default=True)

    with pytest.raises(IntegrityError, match="uq_product_images_one_default"):
        make_image(product, position=1, is_default=True)
    session.rollback()


def test_database_allows_one_default_per_product_and_many_non_defaults(
    session: Session, make_product: MakeProduct, make_image: MakeImage
) -> None:
    """OIMG-3 (data-model): the partial index only covers rows where is_default is true."""
    first, second = make_product(name="A"), make_product(name="B")
    make_image(first, position=0, is_default=True)
    make_image(first, position=1)
    make_image(first, position=2)
    make_image(second, position=0, is_default=True)

    assert len(session.exec(select(ProductImage)).all()) == 4


# --- OIMG-1: upload URL ---------------------------------------------------------------


def test_image_upload_url(
    client: TestClient, owner_headers: H, make_product: MakeProduct, storage: InMemoryStorageService
) -> None:
    """OIMG-1: returns {upload_url, object_key, expires_in}; key is products/{id}/{uuid}.{ext}."""
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/images/upload-url",
        json={"content_type": "image/jpeg", "size_bytes": 5 * MB},
        headers=owner_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"upload_url", "object_key", "expires_in"}
    prefix = f"products/{product.id}/"
    assert body["object_key"].startswith(prefix) and body["object_key"].endswith(".jpg")
    UUID(body["object_key"].removeprefix(prefix).removesuffix(".jpg"))
    assert body["expires_in"] == 300
    assert storage.presigned == [(body["object_key"], "image/jpeg", 300)]


def test_image_upload_url_limit_reached_returns_409(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_image: MakeImage
) -> None:
    """OIMG-1: product already has 5 images → 409 IMAGE_LIMIT_REACHED."""
    product = make_product()
    for position in range(5):
        make_image(product, position=position, is_default=position == 0)

    response = client.post(
        f"/owner/products/{product.id}/images/upload-url",
        json={"content_type": "image/jpeg", "size_bytes": 1000},
        headers=owner_headers,
    )

    assert response.status_code == 409
    assert response.json()["code"] == "IMAGE_LIMIT_REACHED"


def test_image_upload_url_bad_type_returns_422(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OIMG-1: SVG (or any non jpeg/png/webp) → 422 UNSUPPORTED_IMAGE_TYPE."""
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/images/upload-url",
        json={"content_type": "image/svg+xml", "size_bytes": 1000},
        headers=owner_headers,
    )

    assert response.status_code == 422
    assert response.json()["code"] == "UNSUPPORTED_IMAGE_TYPE"


def test_image_upload_url_over_5mb_returns_422(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OIMG-1: over 5 MB → 422 IMAGE_TOO_LARGE."""
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/images/upload-url",
        json={"content_type": "image/png", "size_bytes": 5 * MB + 1},
        headers=owner_headers,
    )

    assert response.status_code == 422
    assert response.json()["code"] == "IMAGE_TOO_LARGE"


def test_image_upload_url_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OIMG-1: unknown product → 404 PRODUCT_NOT_FOUND."""
    response = client.post(
        f"/owner/products/{uuid4()}/images/upload-url",
        json={"content_type": "image/png", "size_bytes": 1000},
        headers=owner_headers,
    )

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


# --- OIMG-2: attach -------------------------------------------------------------------


def test_attach_first_image_becomes_default(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OIMG-2: 201 with {id, url, position, is_default}; the first image is the default."""
    product = make_product()
    key = storage.put(_key(product))

    response = client.post(
        f"/owner/products/{product.id}/images", json={"object_key": key}, headers=owner_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "url": f"{FAKE_ASSET_BASE_URL}/{key}",
        "position": 0,
        "is_default": True,
    }
    assert _images(session, product) == [(UUID(body["id"]), 0, True)]


def test_attach_appends_at_last_position_not_default(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
) -> None:
    """OIMG-2: later images append at the last position and are not default."""
    product = make_product()
    make_image(product, position=0, is_default=True)
    make_image(product, position=1)

    response = client.post(
        f"/owner/products/{product.id}/images",
        json={"object_key": storage.put(_key(product, "webp"))},
        headers=owner_headers,
    )

    assert response.status_code == 201
    assert response.json()["position"] == 2
    assert response.json()["is_default"] is False


def test_attach_rechecks_the_image_limit(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OIMG-2: a 6th image is refused with 409 IMAGE_LIMIT_REACHED, even with a valid key."""
    product = make_product()
    for position in range(5):
        make_image(product, position=position, is_default=position == 0)
    key = storage.put(_key(product))

    response = client.post(
        f"/owner/products/{product.id}/images", json={"object_key": key}, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "IMAGE_LIMIT_REACHED"
    assert len(_images(session, product)) == 5


def test_attach_invalid_key_returns_422(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OIMG-2: wrong prefix, missing object, or a key already attached → 422 INVALID_OBJECT_KEY."""
    product = make_product(name="A")
    other = make_product(name="B")
    attached = make_image(product, position=0, is_default=True)
    keys = [
        storage.put(_key(other)),  # another product's prefix
        storage.put(f"brands/{product.id}/{uuid4()}.jpg"),  # wrong prefix
        storage.put(f"products/{product.id}/nested/{uuid4()}.jpg"),  # not a generated key
        _key(product),  # never uploaded
        attached.object_key,  # already attached
    ]

    for key in keys:
        response = client.post(
            f"/owner/products/{product.id}/images", json={"object_key": key}, headers=owner_headers
        )
        assert response.status_code == 422, key
        assert response.json()["code"] == "INVALID_OBJECT_KEY"
    assert len(_images(session, product)) == 1


def test_attach_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OIMG-2: unknown product → 404 PRODUCT_NOT_FOUND."""
    product_id = uuid4()
    response = client.post(
        f"/owner/products/{product_id}/images",
        json={"object_key": f"products/{product_id}/{uuid4()}.jpg"},
        headers=owner_headers,
    )

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


# --- OIMG-3: set default --------------------------------------------------------------


def test_set_default_moves_the_flag_and_returns_all_images(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    session: Session,
) -> None:
    """OIMG-3: the chosen image becomes the only default; all images returned by position."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)
    b = make_image(product, position=1)
    c = make_image(product, position=2)

    response = client.patch(
        f"/owner/products/{product.id}/images/{c.id}/default", headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json() == [
        {"id": str(a.id), "url": _url(a), "position": 0, "is_default": False},
        {"id": str(b.id), "url": _url(b), "position": 1, "is_default": False},
        {"id": str(c.id), "url": _url(c), "position": 2, "is_default": True},
    ]
    assert _images(session, product) == [(a.id, 0, False), (b.id, 1, False), (c.id, 2, True)]


def test_set_default_on_current_default_is_a_no_op(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_image: MakeImage
) -> None:
    """OIMG-3: choosing the current default keeps it default."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)

    response = client.patch(
        f"/owner/products/{product.id}/images/{a.id}/default", headers=owner_headers
    )

    assert response.status_code == 200
    assert [img["is_default"] for img in response.json()] == [True]


def test_set_default_image_of_another_product_returns_404(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_image: MakeImage
) -> None:
    """OIMG-3: image not in this product (or unknown) → 404 IMAGE_NOT_FOUND."""
    product = make_product(name="A")
    make_image(product, position=0, is_default=True)
    foreign = make_image(make_product(name="B"), position=0, is_default=True)

    for image_id in [foreign.id, uuid4()]:
        response = client.patch(
            f"/owner/products/{product.id}/images/{image_id}/default", headers=owner_headers
        )
        assert response.status_code == 404
        assert response.json()["code"] == "IMAGE_NOT_FOUND"


def test_set_default_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OIMG-3: unknown product → 404 PRODUCT_NOT_FOUND."""
    response = client.patch(
        f"/owner/products/{uuid4()}/images/{uuid4()}/default", headers=owner_headers
    )

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


# --- OIMG-4: reorder ------------------------------------------------------------------


def test_reorder_rewrites_positions_and_keeps_default(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    session: Session,
) -> None:
    """OIMG-4: positions become 0..n-1 in the given order; default unchanged."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)
    b = make_image(product, position=1)
    c = make_image(product, position=2)

    response = client.patch(
        f"/owner/products/{product.id}/images/order",
        json={"image_ids": [str(c.id), str(a.id), str(b.id)]},
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json() == [
        {"id": str(c.id), "url": _url(c), "position": 0, "is_default": False},
        {"id": str(a.id), "url": _url(a), "position": 1, "is_default": True},
        {"id": str(b.id), "url": _url(b), "position": 2, "is_default": False},
    ]
    assert _images(session, product) == [(c.id, 0, False), (a.id, 1, True), (b.id, 2, False)]


def test_reorder_with_no_images_and_empty_list(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OIMG-4: a product without images accepts an empty order."""
    product = make_product()

    response = client.patch(
        f"/owner/products/{product.id}/images/order",
        json={"image_ids": []},
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json() == []


def test_reorder_must_contain_exactly_the_products_images(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    session: Session,
) -> None:
    """OIMG-4: missing, extra, duplicated, or foreign ids → 422 INVALID_IMAGE_ORDER."""
    product = make_product(name="A")
    a = make_image(product, position=0, is_default=True)
    b = make_image(product, position=1)
    foreign = make_image(make_product(name="B"), position=0, is_default=True)
    before = _images(session, product)
    orders = [
        [a.id],  # missing one
        [a.id, b.id, foreign.id],  # extra foreign
        [a.id, foreign.id],  # swapped for a foreign id
        [a.id, a.id],  # duplicate, same length
        [a.id, b.id, b.id],  # duplicate, extra
        [a.id, uuid4()],  # unknown id
    ]

    for order in orders:
        response = client.patch(
            f"/owner/products/{product.id}/images/order",
            json={"image_ids": [str(i) for i in order]},
            headers=owner_headers,
        )
        assert response.status_code == 422, order
        assert response.json()["code"] == "INVALID_IMAGE_ORDER"
    assert _images(session, product) == before


def test_reorder_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OIMG-4: unknown product → 404 PRODUCT_NOT_FOUND."""
    response = client.patch(
        f"/owner/products/{uuid4()}/images/order", json={"image_ids": []}, headers=owner_headers
    )

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


# --- OIMG-5: delete -------------------------------------------------------------------


def test_delete_non_default_image_renumbers_positions(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OIMG-5: 204; positions stay contiguous; default unchanged; object deleted."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)
    b = make_image(product, position=1)
    c = make_image(product, position=2)

    response = client.delete(f"/owner/products/{product.id}/images/{b.id}", headers=owner_headers)

    assert response.status_code == 204
    assert _images(session, product) == [(a.id, 0, True), (c.id, 1, False)]
    assert storage.deleted == [b.object_key]


def test_delete_default_image_promotes_lowest_position(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    session: Session,
) -> None:
    """OIMG-5: deleting the default promotes the remaining image with the lowest position."""
    product = make_product()
    a = make_image(product, position=0)
    b = make_image(product, position=1, is_default=True)
    c = make_image(product, position=2)

    response = client.delete(f"/owner/products/{product.id}/images/{b.id}", headers=owner_headers)

    assert response.status_code == 204
    assert _images(session, product) == [(a.id, 0, True), (c.id, 1, False)]


def test_delete_default_at_position_zero_promotes_next(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    session: Session,
) -> None:
    """OIMG-5: deleting the default at position 0 promotes the next image, now at 0."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)
    b = make_image(product, position=1)
    c = make_image(product, position=2)

    client.delete(f"/owner/products/{product.id}/images/{a.id}", headers=owner_headers)

    assert _images(session, product) == [(b.id, 0, True), (c.id, 1, False)]


def test_delete_last_image_leaves_no_default(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    session: Session,
) -> None:
    """OIMG-5: deleting the only image leaves the product with no images."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)

    response = client.delete(f"/owner/products/{product.id}/images/{a.id}", headers=owner_headers)

    assert response.status_code == 204
    assert _images(session, product) == []


def test_delete_image_storage_failure_is_logged_not_raised(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
    session: Session,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """OIMG-5 (ADR 0004): a failed object delete is logged; the row is still deleted."""
    product = make_product()
    a = make_image(product, position=0, is_default=True)
    storage.fail_deletes = True

    with caplog.at_level(logging.WARNING):
        response = client.delete(
            f"/owner/products/{product.id}/images/{a.id}", headers=owner_headers
        )

    assert response.status_code == 204
    assert a.object_key in caplog.text
    assert _images(session, product) == []


def test_delete_image_of_another_product_returns_404(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
) -> None:
    """OIMG-5: image not in this product (or unknown) → 404 IMAGE_NOT_FOUND."""
    product = make_product(name="A")
    foreign = make_image(make_product(name="B"), position=0, is_default=True)

    for image_id in [foreign.id, uuid4()]:
        response = client.delete(
            f"/owner/products/{product.id}/images/{image_id}", headers=owner_headers
        )
        assert response.status_code == 404
        assert response.json()["code"] == "IMAGE_NOT_FOUND"
    assert storage.deleted == []


def test_delete_image_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OIMG-5: unknown product → 404 PRODUCT_NOT_FOUND."""
    response = client.delete(f"/owner/products/{uuid4()}/images/{uuid4()}", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"
