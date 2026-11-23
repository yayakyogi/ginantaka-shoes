"""Owner variants: OVAR-1 … OVAR-3. 401/403 tests live in test_owner_auth.py."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import ProductVariant
from tests.conftest import MakeProduct, MakeVariant

H = dict[str, str]
VALID = {"size_eu": 42, "color": "Hitam", "sku": "NK-AM90-42-BLK", "stock": 7}


# --- OVAR-1: create -------------------------------------------------------------------


def test_create_variant(
    client: TestClient, owner_headers: H, make_product: MakeProduct, session: Session
) -> None:
    """OVAR-1: 201 with {id, size_eu, color, sku, stock}; color and sku are trimmed."""
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/variants",
        json={**VALID, "color": " Hitam ", "sku": " NK-AM90-42-BLK "},
        headers=owner_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body == {"id": body["id"], **VALID}
    variant = session.get(ProductVariant, UUID(body["id"]))
    assert variant is not None and variant.product_id == product.id


@pytest.mark.parametrize("size_eu", [30, 50])
def test_create_variant_size_bounds_inclusive(
    client: TestClient, owner_headers: H, make_product: MakeProduct, size_eu: int
) -> None:
    """OVAR-1: EU sizes 30 and 50 are valid; stock 0 is valid."""
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/variants",
        json={**VALID, "size_eu": size_eu, "stock": 0},
        headers=owner_headers,
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"size_eu": 29}, "size_eu"),
        ({"size_eu": 51}, "size_eu"),
        ({"size_eu": 42.5}, "size_eu"),
        ({"stock": -1}, "stock"),
        ({"stock": 1.0}, "stock"),
        ({"stock": 2**31}, "stock"),
        ({"color": ""}, "color"),
        ({"color": "x" * 31}, "color"),
        ({"sku": "  "}, "sku"),
    ],
)
def test_create_variant_invalid_fields_return_422(
    client: TestClient, owner_headers: H, make_product: MakeProduct, override: dict, field: str
) -> None:
    """OVAR-1: size_eu 30–50, color 1–30 chars, sku non-empty, stock ≥ 0 integer."""
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/variants", json={**VALID, **override}, headers=owner_headers
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert [f["field"] for f in response.json()["fields"]] == [field]


def test_create_variant_duplicate_size_color_returns_409(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-1: same size + color in the product → 409 VARIANT_EXISTS."""
    product = make_product()
    make_variant(product, size_eu=42, color="Hitam", sku="OTHER")

    response = client.post(
        f"/owner/products/{product.id}/variants", json=VALID, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "VARIANT_EXISTS"


def test_create_variant_same_size_color_in_other_product_is_allowed(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-1: the size + color rule is per product."""
    make_variant(make_product(name="Other"), size_eu=42, color="Hitam", sku="OTHER")
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/variants", json=VALID, headers=owner_headers
    )

    assert response.status_code == 201


def test_create_variant_duplicate_sku_returns_409(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-1: SKU is unique across all products → 409 SKU_TAKEN."""
    make_variant(make_product(name="Other"), sku=VALID["sku"])
    product = make_product()

    response = client.post(
        f"/owner/products/{product.id}/variants", json=VALID, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "SKU_TAKEN"


def test_create_variant_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OVAR-1: unknown product → 404 PRODUCT_NOT_FOUND."""
    response = client.post(f"/owner/products/{uuid4()}/variants", json=VALID, headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


# --- OVAR-2: update -------------------------------------------------------------------


def test_update_variant_partial(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-2: only sent fields change."""
    variant = make_variant(make_product(), size_eu=42, color="Hitam", sku="A", stock=5)

    response = client.patch(
        f"/owner/variants/{variant.id}", json={"stock": 0}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": str(variant.id),
        "size_eu": 42,
        "color": "Hitam",
        "sku": "A",
        "stock": 0,
    }


def test_update_variant_keeping_own_sku_and_size_color(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-2: re-sending the variant's own values is not a duplicate of itself."""
    variant = make_variant(make_product(), size_eu=42, color="Hitam", sku="A")

    response = client.patch(
        f"/owner/variants/{variant.id}",
        json={"size_eu": 42, "color": "Hitam", "sku": "A", "stock": 9},
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json()["stock"] == 9


def test_update_variant_duplicate_size_color_returns_409(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-2: moving onto another variant's size + color → 409 VARIANT_EXISTS."""
    product = make_product()
    make_variant(product, size_eu=42, color="Hitam", sku="A")
    variant = make_variant(product, size_eu=43, color="Hitam", sku="B")

    response = client.patch(
        f"/owner/variants/{variant.id}", json={"size_eu": 42}, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "VARIANT_EXISTS"


def test_update_variant_duplicate_sku_returns_409(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OVAR-2: taking another variant's SKU → 409 SKU_TAKEN."""
    product = make_product()
    make_variant(product, size_eu=42, sku="A")
    variant = make_variant(product, size_eu=43, sku="B")

    response = client.patch(
        f"/owner/variants/{variant.id}", json={"sku": "A"}, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "SKU_TAKEN"


@pytest.mark.parametrize(
    "payload", [{"size_eu": 51}, {"stock": -1}, {"color": ""}, {"sku": None}, {"stock": None}]
)
def test_update_variant_invalid_fields_return_422(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_variant: MakeVariant,
    payload: dict,
) -> None:
    """OVAR-2: same field rules as OVAR-1; fields cannot be set to null."""
    variant = make_variant(make_product())

    response = client.patch(f"/owner/variants/{variant.id}", json=payload, headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_update_unknown_variant_returns_404(client: TestClient, owner_headers: H) -> None:
    """OVAR-2: unknown id → 404 VARIANT_NOT_FOUND."""
    response = client.patch(f"/owner/variants/{uuid4()}", json={"stock": 1}, headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "VARIANT_NOT_FOUND"


# --- OVAR-3: delete -------------------------------------------------------------------


def test_delete_variant(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_variant: MakeVariant,
    session: Session,
) -> None:
    """OVAR-3: 204 and the variant is gone."""
    variant = make_variant(make_product())

    response = client.delete(f"/owner/variants/{variant.id}", headers=owner_headers)

    assert response.status_code == 204
    session.expire_all()
    assert session.get(ProductVariant, variant.id) is None


def test_delete_unknown_variant_returns_404(client: TestClient, owner_headers: H) -> None:
    """OVAR-3: unknown id → 404 VARIANT_NOT_FOUND."""
    response = client.delete(f"/owner/variants/{uuid4()}", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "VARIANT_NOT_FOUND"
