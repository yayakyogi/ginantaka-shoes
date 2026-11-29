from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

from app.models import User
from tests.conftest import MakeImage, MakeProduct, MakeUser, MakeVariant, auth_header
from tests.fakes import FAKE_ASSET_BASE_URL


@pytest.mark.parametrize(
    ("ac", "method", "path"),
    [
        ("CART-1", "GET", "/cart"),
        ("CART-2", "POST", "/cart/items"),
        ("CART-3", "PATCH", f"/cart/items/{uuid4()}"),
        ("CART-4", "DELETE", f"/cart/items/{uuid4()}"),
    ],
)
def test_cart_routes_require_customer(
    client: TestClient, owner_headers: dict[str, str], ac: str, method: str, path: str
) -> None:
    """CART-1–CART-4: every route requires authentication and the customer role."""
    for headers, status, code in (
        ({}, 401, "UNAUTHENTICATED"),
        (owner_headers, 403, "FORBIDDEN"),
    ):
        response = client.request(method, path, headers=headers)
        assert response.status_code == status, ac
        assert response.json()["code"] == code


def test_get_cart_creates_one_cart_lazily(
    client: TestClient, session: Session, customer: User, customer_headers: dict[str, str]
) -> None:
    """CART-1: first access creates an empty cart and subsequent reads reuse it."""
    query = text("SELECT count(*) FROM carts WHERE user_id = :user_id")
    params = {"user_id": customer.id}
    assert session.connection().execute(query, params).scalar_one() == 0
    for _ in range(2):
        response = client.get("/cart", headers=customer_headers)
        assert response.status_code == 200
        assert response.json() == {"items": [], "subtotal_idr": 0}
    assert session.connection().execute(query, params).scalar_one() == 1


def test_cart_subtotal_uses_current_availability_and_price(
    client: TestClient,
    session: Session,
    customer_headers: dict[str, str],
    make_product: MakeProduct,
    make_variant: MakeVariant,
    make_image: MakeImage,
) -> None:
    """CART-1: current prices and stock determine totals without dropping items."""
    products = [
        make_product(name, price_idr=100_000, is_active=True)
        for name in ("Available", "Deactivated", "Low stock")
    ]
    image = make_image(products[0], 0, is_default=True)
    variants = [make_variant(product) for product in products]
    variant_ids = [str(variant.id) for variant in variants]
    for variant_id in variant_ids:
        response = client.post(
            "/cart/items", headers=customer_headers, json={"variant_id": variant_id, "quantity": 2}
        )
        assert response.status_code == 200

    products[0].price_idr = 125_000
    products[1].is_active = False
    variants[2].stock = 1
    session.commit()

    response = client.get("/cart", headers=customer_headers).json()
    items = {item["variant"]["id"]: item for item in response["items"]}
    available = items[variant_ids[0]]
    assert available == {
        "id": available["id"],
        "quantity": 2,
        "variant": {"id": variant_ids[0], "size_eu": 42, "color": "Hitam", "stock": 5},
        "product": {
            "id": str(products[0].id),
            "name": "Available",
            "slug": "available",
            "price_idr": 125_000,
            "default_image_url": f"{FAKE_ASSET_BASE_URL}/{image.object_key}",
        },
        "line_total_idr": 250_000,
        "available": True,
    }
    for variant_id in variant_ids[1:]:
        assert items[variant_id]["available"] is False
        assert items[variant_id]["line_total_idr"] == 200_000
    assert response["subtotal_idr"] == 250_000


def test_add_cart_item_accumulates_and_checks_total_quantity(
    client: TestClient,
    customer_headers: dict[str, str],
    make_product: MakeProduct,
    make_variant: MakeVariant,
) -> None:
    """CART-2: repeated adds share a line and cannot exceed current stock."""
    variant = make_variant(make_product(is_active=True), stock=5)
    body = {"variant_id": str(variant.id), "quantity": 2}
    for quantity in (2, 4):
        response = client.post("/cart/items", headers=customer_headers, json=body)
        assert response.status_code == 200
        [item] = response.json()["items"]
        assert item["quantity"] == quantity
    response = client.post("/cart/items", headers=customer_headers, json=body)
    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_STOCK"
    [item] = client.get("/cart", headers=customer_headers).json()["items"]
    assert item["quantity"] == 4
    assert variant.stock == 5


def test_add_cart_item_rejects_inactive_and_unknown_variants(
    client: TestClient,
    customer_headers: dict[str, str],
    make_product: MakeProduct,
    make_variant: MakeVariant,
) -> None:
    """CART-2: inactive products and unknown variants use distinct errors."""
    variant = make_variant(make_product())
    for variant_id, status, code in (
        (str(variant.id), 409, "PRODUCT_UNAVAILABLE"),
        (str(uuid4()), 404, "VARIANT_NOT_FOUND"),
    ):
        response = client.post(
            "/cart/items", headers=customer_headers, json={"variant_id": variant_id, "quantity": 1}
        )
        assert response.status_code == status
        assert response.json()["code"] == code


@pytest.mark.parametrize("quantity", [0, -1, 1.5, "2", True, None])
def test_cart_add_and_patch_require_positive_integer_quantities(
    client: TestClient, customer_headers: dict[str, str], quantity: object
) -> None:
    """CART-2, CART-3: quantities must be positive JSON integers."""
    for method, path, body in (
        ("POST", "/cart/items", {"variant_id": str(uuid4()), "quantity": quantity}),
        ("PATCH", f"/cart/items/{uuid4()}", {"quantity": quantity}),
    ):
        response = client.request(method, path, headers=customer_headers, json=body)
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"


def test_cart_patch_and_delete_scope_items_to_customer(
    client: TestClient,
    customer_headers: dict[str, str],
    make_user: MakeUser,
    make_product: MakeProduct,
    make_variant: MakeVariant,
) -> None:
    """CART-3, CART-4: a customer can change and remove only their own items."""
    variant = make_variant(make_product(is_active=True), stock=5)
    response = client.post(
        "/cart/items", headers=customer_headers, json={"variant_id": str(variant.id), "quantity": 2}
    )
    path = f"/cart/items/{response.json()['items'][0]['id']}"
    other = auth_header(make_user(email="other@example.com"))
    for headers, item_path in ((other, path), (customer_headers, f"/cart/items/{uuid4()}")):
        for method, body in (("PATCH", {"quantity": 1}), ("DELETE", None)):
            response = client.request(method, item_path, headers=headers, json=body)
            assert response.status_code == 404
            assert response.json()["code"] == "CART_ITEM_NOT_FOUND"

    response = client.patch(path, headers=customer_headers, json={"quantity": 6})
    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_STOCK"
    response = client.patch(path, headers=customer_headers, json={"quantity": 1})
    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 1
    response = client.delete(path, headers=customer_headers)
    assert response.status_code == 200
    assert response.json() == {"items": [], "subtotal_idr": 0}


@pytest.mark.parametrize("target", ["product", "variant", "user"])
def test_cart_items_cascade_when_referenced_rows_are_deleted(
    client: TestClient,
    session: Session,
    customer: User,
    customer_headers: dict[str, str],
    make_product: MakeProduct,
    make_variant: MakeVariant,
    target: str,
) -> None:
    """CART-1, OPRD-5, OVAR-3: database cascades remove cart items."""
    product = make_product(is_active=True)
    variant = make_variant(product)
    response = client.post(
        "/cart/items", headers=customer_headers, json={"variant_id": str(variant.id), "quantity": 1}
    )
    item_id = response.json()["items"][0]["id"]
    session.delete({"product": product, "variant": variant, "user": customer}[target])
    session.commit()

    query = text("SELECT count(*) FROM cart_items WHERE id = :item_id")
    assert session.connection().execute(query, {"item_id": item_id}).scalar_one() == 0
