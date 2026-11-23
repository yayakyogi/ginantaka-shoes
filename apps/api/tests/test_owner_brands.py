"""Owner brands and logos: OBRD-1 … OBRD-7. 401/403 tests live in test_owner_auth.py."""

import logging
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Brand
from tests.conftest import MakeBrand, MakeProduct
from tests.fakes import FAKE_ASSET_BASE_URL, InMemoryStorageService

H = dict[str, str]
MB = 1024 * 1024


def _logo_key(brand: Brand, ext: str = "png") -> str:
    return f"brands/{brand.id}/{uuid4()}.{ext}"


# --- OBRD-1: list ---------------------------------------------------------------------


def test_list_brands_sorted_with_logo_url_and_product_count(
    client: TestClient, owner_headers: H, make_brand: MakeBrand, make_product: MakeProduct
) -> None:
    """OBRD-1: {id, name, slug, logo_url, product_count}, sorted by name, logo_url null if none."""
    puma = make_brand(name="Puma")
    adidas = make_brand(name="adidas", logo_key="brands/x/logo.png")
    make_product(name="A", brand=puma)

    response = client.get("/owner/brands", headers=owner_headers)

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(adidas.id),
            "name": "adidas",
            "slug": "adidas",
            "logo_url": f"{FAKE_ASSET_BASE_URL}/brands/x/logo.png",
            "product_count": 0,
        },
        {"id": str(puma.id), "name": "Puma", "slug": "puma", "logo_url": None, "product_count": 1},
    ]


# --- OBRD-2: create -------------------------------------------------------------------


def test_create_brand(client: TestClient, owner_headers: H) -> None:
    """OBRD-2: 201 with the brand, slug generated, no logo."""
    response = client.post("/owner/brands", json={"name": "New Balance"}, headers=owner_headers)

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "New Balance",
        "slug": "new-balance",
        "logo_url": None,
        "product_count": 0,
    }


def test_create_brand_duplicate_name_returns_409(
    client: TestClient, owner_headers: H, make_brand: MakeBrand
) -> None:
    """OBRD-2: duplicate name (case-insensitive) → 409 BRAND_NAME_TAKEN."""
    make_brand(name="Nike")

    response = client.post("/owner/brands", json={"name": "nike"}, headers=owner_headers)

    assert response.status_code == 409
    assert response.json()["code"] == "BRAND_NAME_TAKEN"


@pytest.mark.parametrize("name", ["", "x" * 51])
def test_create_brand_invalid_name_returns_422(
    client: TestClient, owner_headers: H, name: str
) -> None:
    """OBRD-2: name must be 1–50 characters → 422 VALIDATION_ERROR."""
    response = client.post("/owner/brands", json={"name": name}, headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


# --- OBRD-3: update -------------------------------------------------------------------


def test_update_brand(client: TestClient, owner_headers: H, make_brand: MakeBrand) -> None:
    """OBRD-3: rename regenerates the slug."""
    brand = make_brand(name="Adidas")

    response = client.patch(
        f"/owner/brands/{brand.id}", json={"name": "Adidas Originals"}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Adidas Originals"
    assert response.json()["slug"] == "adidas-originals"


def test_update_brand_duplicate_name_returns_409(
    client: TestClient, owner_headers: H, make_brand: MakeBrand
) -> None:
    """OBRD-3: duplicate name → 409 BRAND_NAME_TAKEN."""
    make_brand(name="Nike")
    brand = make_brand(name="Puma")

    response = client.patch(
        f"/owner/brands/{brand.id}", json={"name": "NIKE"}, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "BRAND_NAME_TAKEN"


def test_update_unknown_brand_returns_404(client: TestClient, owner_headers: H) -> None:
    """OBRD-3: unknown id → 404 BRAND_NOT_FOUND."""
    response = client.patch(f"/owner/brands/{uuid4()}", json={"name": "X"}, headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "BRAND_NOT_FOUND"


# --- OBRD-4: delete -------------------------------------------------------------------


def test_delete_brand_deletes_logo_object(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OBRD-4: 204, the brand is gone, and its logo object is deleted."""
    brand = make_brand()
    key = storage.put(_logo_key(brand))
    brand.logo_key = key
    session.add(brand)
    session.commit()

    response = client.delete(f"/owner/brands/{brand.id}", headers=owner_headers)

    assert response.status_code == 204
    session.expire_all()
    assert session.get(Brand, brand.id) is None
    assert storage.deleted == [key]


def test_delete_brand_without_logo(
    client: TestClient, owner_headers: H, make_brand: MakeBrand, storage: InMemoryStorageService
) -> None:
    """OBRD-4: a brand without a logo deletes nothing from storage."""
    brand = make_brand()

    response = client.delete(f"/owner/brands/{brand.id}", headers=owner_headers)

    assert response.status_code == 204
    assert storage.deleted == []


def test_delete_brand_in_use_returns_409(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    make_product: MakeProduct,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OBRD-4: a brand with products → 409 BRAND_IN_USE; the logo is kept."""
    brand = make_brand(logo_key="brands/x/logo.png")
    make_product(brand=brand)

    response = client.delete(f"/owner/brands/{brand.id}", headers=owner_headers)

    assert response.status_code == 409
    assert response.json()["code"] == "BRAND_IN_USE"
    assert storage.deleted == []
    session.expire_all()
    assert session.get(Brand, brand.id) is not None


def test_delete_brand_storage_failure_is_logged_not_raised(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
    session: Session,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """OBRD-4 (ADR 0004): a failed object delete is logged; the brand is still deleted."""
    brand = make_brand(logo_key="brands/x/logo.png")
    storage.fail_deletes = True

    with caplog.at_level(logging.WARNING):
        response = client.delete(f"/owner/brands/{brand.id}", headers=owner_headers)

    assert response.status_code == 204
    assert "brands/x/logo.png" in caplog.text
    session.expire_all()
    assert session.get(Brand, brand.id) is None


def test_delete_unknown_brand_returns_404(client: TestClient, owner_headers: H) -> None:
    """OBRD-4: unknown id → 404 BRAND_NOT_FOUND."""
    response = client.delete(f"/owner/brands/{uuid4()}", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "BRAND_NOT_FOUND"


# --- OBRD-5: logo upload URL ----------------------------------------------------------


def test_logo_upload_url(
    client: TestClient, owner_headers: H, make_brand: MakeBrand, storage: InMemoryStorageService
) -> None:
    """OBRD-5: returns {upload_url, object_key, expires_in}; key is brands/{id}/{uuid}.{ext}."""
    brand = make_brand()

    response = client.post(
        f"/owner/brands/{brand.id}/logo/upload-url",
        json={"content_type": "image/webp", "size_bytes": 2 * MB},
        headers=owner_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"upload_url", "object_key", "expires_in"}
    assert body["expires_in"] == 300
    prefix = f"brands/{brand.id}/"
    assert body["object_key"].startswith(prefix) and body["object_key"].endswith(".webp")
    UUID(body["object_key"].removeprefix(prefix).removesuffix(".webp"))
    assert storage.presigned == [(body["object_key"], "image/webp", 300)]
    assert body["upload_url"] == storage.presigned_put_url(body["object_key"], "image/webp", 300)


@pytest.mark.parametrize("content_type", ["image/svg+xml", "image/gif", "application/pdf"])
def test_logo_upload_url_bad_type_returns_422(
    client: TestClient, owner_headers: H, make_brand: MakeBrand, content_type: str
) -> None:
    """OBRD-5: type other than jpeg/png/webp → 422 UNSUPPORTED_IMAGE_TYPE."""
    brand = make_brand()

    response = client.post(
        f"/owner/brands/{brand.id}/logo/upload-url",
        json={"content_type": content_type, "size_bytes": 1000},
        headers=owner_headers,
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "UNSUPPORTED_IMAGE_TYPE",
        "message": response.json()["message"],
    }


def test_logo_upload_url_over_2mb_returns_422(
    client: TestClient, owner_headers: H, make_brand: MakeBrand
) -> None:
    """OBRD-5: over 2 MB → 422 IMAGE_TOO_LARGE."""
    brand = make_brand()

    response = client.post(
        f"/owner/brands/{brand.id}/logo/upload-url",
        json={"content_type": "image/png", "size_bytes": 2 * MB + 1},
        headers=owner_headers,
    )

    assert response.status_code == 422
    assert response.json()["code"] == "IMAGE_TOO_LARGE"


@pytest.mark.parametrize("size_bytes", [0, -1])
def test_logo_upload_url_non_positive_size_returns_422(
    client: TestClient, owner_headers: H, make_brand: MakeBrand, size_bytes: int
) -> None:
    """OBRD-5: size_bytes must be positive → 422 VALIDATION_ERROR."""
    brand = make_brand()

    response = client.post(
        f"/owner/brands/{brand.id}/logo/upload-url",
        json={"content_type": "image/png", "size_bytes": size_bytes},
        headers=owner_headers,
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_logo_upload_url_unknown_brand_returns_404(client: TestClient, owner_headers: H) -> None:
    """OBRD-5: unknown brand → 404 BRAND_NOT_FOUND."""
    response = client.post(
        f"/owner/brands/{uuid4()}/logo/upload-url",
        json={"content_type": "image/png", "size_bytes": 1000},
        headers=owner_headers,
    )

    assert response.status_code == 404
    assert response.json()["code"] == "BRAND_NOT_FOUND"


# --- OBRD-6: set logo -----------------------------------------------------------------


def test_set_logo(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OBRD-6: an uploaded key under brands/{id}/ is saved; the brand is returned."""
    brand = make_brand()
    key = storage.put(_logo_key(brand))

    response = client.put(
        f"/owner/brands/{brand.id}/logo", json={"object_key": key}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json()["logo_url"] == f"{FAKE_ASSET_BASE_URL}/{key}"
    assert response.json()["id"] == str(brand.id)
    session.refresh(brand)
    assert brand.logo_key == key
    assert storage.deleted == []


def test_set_logo_replaces_and_deletes_old_object(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OBRD-6: replacing a logo deletes the old object."""
    brand = make_brand()
    old_key = storage.put(_logo_key(brand))
    brand.logo_key = old_key
    session.add(brand)
    session.commit()
    new_key = storage.put(_logo_key(brand, "jpg"))

    response = client.put(
        f"/owner/brands/{brand.id}/logo", json={"object_key": new_key}, headers=owner_headers
    )

    assert response.status_code == 200
    session.refresh(brand)
    assert brand.logo_key == new_key
    assert storage.deleted == [old_key]


def test_set_logo_same_key_again_deletes_nothing(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OBRD-6: re-sending the current key keeps the object."""
    brand = make_brand()
    key = storage.put(_logo_key(brand))
    brand.logo_key = key
    session.add(brand)
    session.commit()

    response = client.put(
        f"/owner/brands/{brand.id}/logo", json={"object_key": key}, headers=owner_headers
    )

    assert response.status_code == 200
    assert storage.deleted == []


def test_set_logo_invalid_key_returns_422(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
) -> None:
    """OBRD-6: wrong prefix, another brand's prefix, or missing object → 422 INVALID_OBJECT_KEY."""
    brand = make_brand(name="Nike")
    other = make_brand(name="Puma")
    keys = [
        storage.put(_logo_key(other)),  # another brand's prefix
        storage.put(f"products/{brand.id}/{uuid4()}.png"),  # wrong prefix
        storage.put(f"brands/{brand.id}/../{other.id}/{uuid4()}.png"),  # traversal
        _logo_key(brand),  # right prefix, never uploaded
    ]

    for key in keys:
        response = client.put(
            f"/owner/brands/{brand.id}/logo", json={"object_key": key}, headers=owner_headers
        )
        assert response.status_code == 422, key
        assert response.json()["code"] == "INVALID_OBJECT_KEY"


def test_set_logo_unknown_brand_returns_404(client: TestClient, owner_headers: H) -> None:
    """OBRD-6: unknown brand → 404 BRAND_NOT_FOUND."""
    brand_id = uuid4()
    response = client.put(
        f"/owner/brands/{brand_id}/logo",
        json={"object_key": f"brands/{brand_id}/{uuid4()}.png"},
        headers=owner_headers,
    )

    assert response.status_code == 404
    assert response.json()["code"] == "BRAND_NOT_FOUND"


# --- OBRD-7: delete logo --------------------------------------------------------------


def test_delete_logo(
    client: TestClient,
    owner_headers: H,
    make_brand: MakeBrand,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OBRD-7: clears logo_key, deletes the object, 204."""
    brand = make_brand()
    key = storage.put(_logo_key(brand))
    brand.logo_key = key
    session.add(brand)
    session.commit()

    response = client.delete(f"/owner/brands/{brand.id}/logo", headers=owner_headers)

    assert response.status_code == 204
    session.refresh(brand)
    assert brand.logo_key is None
    assert storage.deleted == [key]


def test_delete_logo_when_none_is_set(
    client: TestClient, owner_headers: H, make_brand: MakeBrand, storage: InMemoryStorageService
) -> None:
    """OBRD-7: no logo → still 204, nothing deleted."""
    brand = make_brand()

    response = client.delete(f"/owner/brands/{brand.id}/logo", headers=owner_headers)

    assert response.status_code == 204
    assert storage.deleted == []


def test_delete_logo_unknown_brand_returns_404(client: TestClient, owner_headers: H) -> None:
    """OBRD-7: unknown brand → 404 BRAND_NOT_FOUND."""
    response = client.delete(f"/owner/brands/{uuid4()}/logo", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "BRAND_NOT_FOUND"
