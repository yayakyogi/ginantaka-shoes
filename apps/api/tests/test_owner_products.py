"""Owner products: OPRD-1 … OPRD-5. 401/403 tests live in test_owner_auth.py."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Product, ProductImage, ProductVariant
from tests.conftest import MakeBrand, MakeCategory, MakeImage, MakeProduct, MakeVariant
from tests.fakes import FAKE_ASSET_BASE_URL, InMemoryStorageService

H = dict[str, str]


def _set_created_at(session: Session, product: Product, when: datetime) -> None:
    product.created_at = when
    session.add(product)
    session.commit()


def _ids(body: dict) -> list[str]:
    return [item["id"] for item in body["items"]]


# --- OPRD-1: list ---------------------------------------------------------------------


def test_list_products_item_shape_and_aggregates(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_variant: MakeVariant,
    make_image: MakeImage,
) -> None:
    """OPRD-1: item has the CAT-3 fields plus is_active, variant_count, total_stock."""
    product = make_product(name="Air Max 90", price_idr=1_799_000)
    make_variant(product, size_eu=41, stock=3)
    make_variant(product, size_eu=42, stock=0)
    make_image(product, position=1)
    default = make_image(product, position=0, is_default=True)

    response = client.get("/owner/products", headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    assert (body["total"], body["limit"], body["offset"]) == (1, 20, 0)
    category, brand = body["items"][0]["category"], body["items"][0]["brand"]
    assert body["items"] == [
        {
            "id": str(product.id),
            "name": "Air Max 90",
            "slug": "air-max-90",
            "price_idr": 1_799_000,
            "category": {"id": category["id"], "name": "Sneakers", "slug": "sneakers"},
            "brand": {"id": brand["id"], "name": "Nike", "slug": "nike"},
            "default_image_url": f"{FAKE_ASSET_BASE_URL}/{default.object_key}",
            "in_stock": True,
            "is_active": False,
            "variant_count": 2,
            "total_stock": 3,
        }
    ]


def test_list_products_without_variants_or_images(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-1: no variants → counts 0, in_stock false; no images → default_image_url null."""
    make_product()

    item = client.get("/owner/products", headers=owner_headers).json()["items"][0]

    assert item["variant_count"] == 0
    assert item["total_stock"] == 0
    assert item["in_stock"] is False
    assert item["default_image_url"] is None


def test_list_products_out_of_stock_variants(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_variant: MakeVariant
) -> None:
    """OPRD-1: in_stock is false when every variant has stock 0."""
    product = make_product()
    make_variant(product, size_eu=40, stock=0)

    item = client.get("/owner/products", headers=owner_headers).json()["items"][0]

    assert item["in_stock"] is False
    assert item["variant_count"] == 1


def test_list_products_includes_inactive_newest_first(
    client: TestClient, owner_headers: H, make_product: MakeProduct, session: Session
) -> None:
    """OPRD-1: inactive products included; sorted by created_at desc."""
    now = datetime.now(UTC)
    old = make_product(name="Old", is_active=True)
    new = make_product(name="New", is_active=False)
    mid = make_product(name="Mid", is_active=True)
    _set_created_at(session, old, now - timedelta(days=2))
    _set_created_at(session, mid, now - timedelta(days=1))
    _set_created_at(session, new, now)

    body = client.get("/owner/products", headers=owner_headers).json()

    assert _ids(body) == [str(new.id), str(mid.id), str(old.id)]


def test_list_products_ties_broken_by_id_desc(
    client: TestClient, owner_headers: H, make_product: MakeProduct, session: Session
) -> None:
    """OPRD-1 (ADR 0007): equal created_at → id desc, so pagination is stable."""
    when = datetime.now(UTC)
    products = [make_product(name=f"P{i}") for i in range(5)]
    for product in products:
        _set_created_at(session, product, when)
    expected = sorted((str(p.id) for p in products), reverse=True)

    page1 = client.get("/owner/products?limit=2", headers=owner_headers).json()
    page2 = client.get("/owner/products?limit=2&offset=2", headers=owner_headers).json()
    page3 = client.get("/owner/products?limit=2&offset=4", headers=owner_headers).json()

    assert _ids(page1) + _ids(page2) + _ids(page3) == expected
    assert page1["total"] == page3["total"] == 5
    assert (page2["limit"], page2["offset"]) == (2, 2)


def test_list_products_search_is_case_insensitive_substring(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-1: `q` matches part of the name, ignoring case; LIKE wildcards are literal."""
    air = make_product(name="Nike Air Max")
    make_product(name="Ultraboost")
    pct = make_product(name="Diskon 100% Edition")

    assert _ids(client.get("/owner/products?q=aIR", headers=owner_headers).json()) == [str(air.id)]
    assert _ids(client.get("/owner/products?q=0%25", headers=owner_headers).json()) == [str(pct.id)]
    assert client.get("/owner/products?q=_", headers=owner_headers).json()["total"] == 0


def test_list_products_filter_by_category_brand_and_active(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_category: MakeCategory,
    make_brand: MakeBrand,
) -> None:
    """OPRD-1: `category` and `brand` filter by slug; `is_active` filters both ways."""
    running, boots = make_category(name="Running"), make_category(name="Boots")
    nike, puma = make_brand(name="Nike"), make_brand(name="Puma")
    a = make_product(name="A", category=running, brand=nike, is_active=True)
    b = make_product(name="B", category=running, brand=puma, is_active=False)
    c = make_product(name="C", category=boots, brand=nike, is_active=False)

    def ids(query: str) -> set[str]:
        return set(_ids(client.get(f"/owner/products?{query}", headers=owner_headers).json()))

    assert ids("category=running") == {str(a.id), str(b.id)}
    assert ids("brand=nike") == {str(a.id), str(c.id)}
    assert ids("category=running&brand=nike") == {str(a.id)}
    assert ids("is_active=true") == {str(a.id)}
    assert ids("is_active=false") == {str(b.id), str(c.id)}
    assert ids("category=boots&is_active=false") == {str(c.id)}


def test_list_products_unknown_slug_returns_empty_list(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-1: unknown category/brand slug → empty list, not an error."""
    make_product()

    for query in ["category=nope", "brand=nope"]:
        response = client.get(f"/owner/products?{query}", headers=owner_headers)
        assert response.status_code == 200
        assert response.json()["items"] == []
        assert response.json()["total"] == 0


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "is_active=maybe"])
def test_list_products_invalid_query_returns_422(
    client: TestClient, owner_headers: H, query: str
) -> None:
    """OPRD-1 (API PRD §1 pagination): limit 1–100, offset ≥ 0 → else 422 VALIDATION_ERROR."""
    response = client.get(f"/owner/products?{query}", headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


# --- OPRD-2: create -------------------------------------------------------------------


def test_create_product(
    client: TestClient,
    owner_headers: H,
    make_category: MakeCategory,
    make_brand: MakeBrand,
    session: Session,
) -> None:
    """OPRD-2: 201 with the full product; is_active defaults to false; slug generated."""
    category, brand = make_category(), make_brand()

    response = client.post(
        "/owner/products",
        json={
            "name": "  Air Max 90 ",
            "price_idr": 1_500_000,
            "category_id": str(category.id),
            "brand_id": str(brand.id),
        },
        headers=owner_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Air Max 90"
    assert body["slug"] == "air-max-90"
    assert body["price_idr"] == 1_500_000
    assert body["description"] is None
    assert body["is_active"] is False
    assert body["category"] == {"id": str(category.id), "name": "Sneakers", "slug": "sneakers"}
    assert body["brand"] == {"id": str(brand.id), "name": "Nike", "slug": "nike"}
    assert body["images"] == [] and body["variants"] == []
    assert (body["variant_count"], body["total_stock"], body["in_stock"]) == (0, 0, False)
    assert body["default_image_url"] is None
    assert session.get(Product, UUID(body["id"])) is not None


def test_create_product_with_optional_fields(
    client: TestClient, owner_headers: H, make_category: MakeCategory, make_brand: MakeBrand
) -> None:
    """OPRD-2: description and is_active are accepted."""
    category, brand = make_category(), make_brand()

    response = client.post(
        "/owner/products",
        json={
            "name": "Air Max 90",
            "description": "Sepatu klasik.",
            "price_idr": 1_500_000,
            "category_id": str(category.id),
            "brand_id": str(brand.id),
            "is_active": True,
        },
        headers=owner_headers,
    )

    assert response.status_code == 201
    assert response.json()["description"] == "Sepatu klasik."
    assert response.json()["is_active"] is True


def test_create_product_slug_is_unique(
    client: TestClient,
    owner_headers: H,
    make_category: MakeCategory,
    make_brand: MakeBrand,
) -> None:
    """OPRD-2: same name twice → second slug gets `-2`."""
    payload = {
        "name": "Air Max 90",
        "price_idr": 1_500_000,
        "category_id": str(make_category().id),
        "brand_id": str(make_brand().id),
    }

    first = client.post("/owner/products", json=payload, headers=owner_headers).json()
    second = client.post("/owner/products", json=payload, headers=owner_headers).json()

    assert (first["slug"], second["slug"]) == ("air-max-90", "air-max-90-2")


def test_create_product_unknown_category_or_brand_returns_422(
    client: TestClient, owner_headers: H, make_category: MakeCategory, make_brand: MakeBrand
) -> None:
    """OPRD-2: unknown category → 422 CATEGORY_NOT_FOUND; unknown brand → 422 BRAND_NOT_FOUND."""
    category, brand = make_category(), make_brand()
    base = {"name": "X", "price_idr": 1000}

    r1 = client.post(
        "/owner/products",
        json={**base, "category_id": str(uuid4()), "brand_id": str(brand.id)},
        headers=owner_headers,
    )
    r2 = client.post(
        "/owner/products",
        json={**base, "category_id": str(category.id), "brand_id": str(uuid4())},
        headers=owner_headers,
    )

    assert (r1.status_code, r1.json()["code"]) == (422, "CATEGORY_NOT_FOUND")
    assert (r2.status_code, r2.json()["code"]) == (422, "BRAND_NOT_FOUND")


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"price_idr": 0}, "price_idr"),
        ({"price_idr": -5}, "price_idr"),
        ({"price_idr": 1500.5}, "price_idr"),
        ({"price_idr": 1500.0}, "price_idr"),
        ({"price_idr": "1500"}, "price_idr"),
        ({"price_idr": 2**31}, "price_idr"),
        ({"name": ""}, "name"),
        ({"name": "x" * 151}, "name"),
        ({"description": "x" * 5001}, "description"),
        ({"is_active": None}, "is_active"),
    ],
)
def test_create_product_invalid_fields_return_422(
    client: TestClient,
    owner_headers: H,
    make_category: MakeCategory,
    make_brand: MakeBrand,
    override: dict,
    field: str,
) -> None:
    """OPRD-2: price_idr is a positive integer (no floats), name 1–150, description ≤ 5000."""
    payload = {
        "name": "Air Max 90",
        "price_idr": 1_500_000,
        "category_id": str(make_category().id),
        "brand_id": str(make_brand().id),
        **override,
    }

    response = client.post("/owner/products", json=payload, headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert [f["field"] for f in response.json()["fields"]] == [field]


# --- OPRD-3: detail -------------------------------------------------------------------


def test_get_product_detail_includes_inactive_images_and_variants(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_variant: MakeVariant,
    make_image: MakeImage,
) -> None:
    """OPRD-3: inactive product detail; images by position; variants by size then color."""
    product = make_product(description="Klasik", is_active=False)
    v43 = make_variant(product, size_eu=43, color="Hitam", sku="A1", stock=2)
    v41p = make_variant(product, size_eu=41, color="Putih", sku="A2", stock=0)
    v41h = make_variant(product, size_eu=41, color="Hitam", sku="A3", stock=4)
    img1 = make_image(product, position=1)
    img0 = make_image(product, position=0, is_default=True)

    response = client.get(f"/owner/products/{product.id}", headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["is_active"] is False
    assert body["description"] == "Klasik"
    assert body["images"] == [
        {
            "id": str(img0.id),
            "url": f"{FAKE_ASSET_BASE_URL}/{img0.object_key}",
            "position": 0,
            "is_default": True,
        },
        {
            "id": str(img1.id),
            "url": f"{FAKE_ASSET_BASE_URL}/{img1.object_key}",
            "position": 1,
            "is_default": False,
        },
    ]
    assert body["variants"] == [
        {"id": str(v41h.id), "size_eu": 41, "color": "Hitam", "sku": "A3", "stock": 4},
        {"id": str(v41p.id), "size_eu": 41, "color": "Putih", "sku": "A2", "stock": 0},
        {"id": str(v43.id), "size_eu": 43, "color": "Hitam", "sku": "A1", "stock": 2},
    ]
    assert (body["variant_count"], body["total_stock"], body["in_stock"]) == (3, 6, True)
    assert body["default_image_url"] == f"{FAKE_ASSET_BASE_URL}/{img0.object_key}"


def test_get_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OPRD-3: unknown id → 404 PRODUCT_NOT_FOUND."""
    response = client.get(f"/owner/products/{uuid4()}", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


def test_get_product_malformed_id_returns_422(client: TestClient, owner_headers: H) -> None:
    """OPRD-3 (ADR 0007): malformed id → 422 VALIDATION_ERROR."""
    response = client.get("/owner/products/not-a-uuid", headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


# --- OPRD-4: update -------------------------------------------------------------------


def test_update_product_partial(
    client: TestClient, owner_headers: H, make_product: MakeProduct, make_category: MakeCategory
) -> None:
    """OPRD-4: only sent fields change; slug stays when the name is not sent."""
    product = make_product(name="Air Max 90", description="Lama")
    new_category = make_category(name="Running")

    response = client.patch(
        f"/owner/products/{product.id}",
        json={"price_idr": 1_299_000, "is_active": True, "category_id": str(new_category.id)},
        headers=owner_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["price_idr"] == 1_299_000
    assert body["is_active"] is True
    assert body["category"]["id"] == str(new_category.id)
    assert body["name"] == "Air Max 90"
    assert body["slug"] == "air-max-90"
    assert body["description"] == "Lama"


def test_update_product_name_regenerates_slug(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-4: changing the name regenerates the slug, unique among other products."""
    make_product(name="Air Force 1")
    product = make_product(name="Air Max 90")

    response = client.patch(
        f"/owner/products/{product.id}", json={"name": "Air Force 1"}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json()["slug"] == "air-force-1-2"


def test_update_product_same_name_keeps_slug(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-4: re-sending the current name does not suffix the product's own slug."""
    product = make_product(name="Air Max 90")

    response = client.patch(
        f"/owner/products/{product.id}", json={"name": "Air Max 90"}, headers=owner_headers
    )

    assert response.json()["slug"] == "air-max-90"


def test_update_product_clears_description_with_null(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-4: description is optional, so null clears it."""
    product = make_product(description="Lama")

    response = client.patch(
        f"/owner/products/{product.id}", json={"description": None}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"name": None},
        {"price_idr": None},
        {"price_idr": 0},
        {"price_idr": 99.9},
        {"category_id": None},
        {"brand_id": None},
        {"is_active": None},
    ],
)
def test_update_product_invalid_fields_return_422(
    client: TestClient, owner_headers: H, make_product: MakeProduct, payload: dict
) -> None:
    """OPRD-4: same field rules as OPRD-2; required fields cannot be set to null."""
    product = make_product()

    response = client.patch(f"/owner/products/{product.id}", json=payload, headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_update_product_unknown_category_or_brand_returns_422(
    client: TestClient, owner_headers: H, make_product: MakeProduct
) -> None:
    """OPRD-4: unknown category/brand → 422 CATEGORY_NOT_FOUND / BRAND_NOT_FOUND."""
    product = make_product()

    r1 = client.patch(
        f"/owner/products/{product.id}", json={"category_id": str(uuid4())}, headers=owner_headers
    )
    r2 = client.patch(
        f"/owner/products/{product.id}", json={"brand_id": str(uuid4())}, headers=owner_headers
    )

    assert (r1.status_code, r1.json()["code"]) == (422, "CATEGORY_NOT_FOUND")
    assert (r2.status_code, r2.json()["code"]) == (422, "BRAND_NOT_FOUND")


def test_update_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OPRD-4: unknown id → 404 PRODUCT_NOT_FOUND."""
    response = client.patch(
        f"/owner/products/{uuid4()}", json={"price_idr": 1000}, headers=owner_headers
    )

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


# --- OPRD-5: delete -------------------------------------------------------------------


def test_delete_product_cascades_and_deletes_image_objects(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_variant: MakeVariant,
    make_image: MakeImage,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OPRD-5: hard delete; variants and images cascade; image objects deleted; 204."""
    product = make_product()
    other = make_product(name="Other")
    make_variant(product)
    keep_variant = make_variant(other)
    images = [make_image(product, position=0, is_default=True), make_image(product, position=1)]
    keep_image = make_image(other, position=0, is_default=True)
    deleted_keys = sorted(image.object_key for image in images)

    response = client.delete(f"/owner/products/{product.id}", headers=owner_headers)

    assert response.status_code == 204
    session.expire_all()
    assert session.get(Product, product.id) is None
    assert session.exec(select(ProductVariant.id)).all() == [keep_variant.id]
    assert session.exec(select(ProductImage.id)).all() == [keep_image.id]
    assert sorted(storage.deleted) == deleted_keys


def test_delete_product_storage_failure_is_logged_not_raised(
    client: TestClient,
    owner_headers: H,
    make_product: MakeProduct,
    make_image: MakeImage,
    storage: InMemoryStorageService,
    session: Session,
) -> None:
    """OPRD-5 (ADR 0004): failed object deletes do not fail the request."""
    product = make_product()
    make_image(product, position=0, is_default=True)
    storage.fail_deletes = True

    response = client.delete(f"/owner/products/{product.id}", headers=owner_headers)

    assert response.status_code == 204
    session.expire_all()
    assert session.get(Product, product.id) is None


def test_delete_unknown_product_returns_404(client: TestClient, owner_headers: H) -> None:
    """OPRD-5: unknown id → 404 PRODUCT_NOT_FOUND."""
    response = client.delete(f"/owner/products/{uuid4()}", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"
