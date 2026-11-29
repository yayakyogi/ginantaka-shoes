import pytest
from fastapi.testclient import TestClient

from tests.conftest import MakeBrand, MakeCategory, MakeImage, MakeProduct, MakeVariant
from tests.fakes import FAKE_ASSET_BASE_URL


def test_categories_sorted_with_public_fields(
    client: TestClient, make_category: MakeCategory
) -> None:
    """CAT-1: guests see every category sorted by name."""
    last = make_category("Sneakers")
    first = make_category("Boots")
    response = client.get("/categories")

    assert response.status_code == 200
    assert response.json() == [
        {"id": str(category.id), "name": category.name, "slug": category.slug}
        for category in (first, last)
    ]


def test_brands_sorted_with_optional_logo(client: TestClient, make_brand: MakeBrand) -> None:
    """CAT-2: guests see brand information and the optional public logo URL."""
    last = make_brand("Zen")
    first = make_brand("Apex", logo_key="brands/demo/logo.jpg")

    response = client.get("/brands")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(first.id),
            "name": "Apex",
            "slug": "apex",
            "logo_url": f"{FAKE_ASSET_BASE_URL}/{first.logo_key}",
        },
        {"id": str(last.id), "name": "Zen", "slug": "zen", "logo_url": None},
    ]


def test_products_filter_only_active_and_paginate_stably(
    client: TestClient,
    make_product: MakeProduct,
    make_category: MakeCategory,
    make_brand: MakeBrand,
    make_variant: MakeVariant,
    make_image: MakeImage,
) -> None:
    """CAT-3: list and total use the same filters with a UUID tie-breaker."""
    category = make_category("Running")
    brand = make_brand("Apex")
    first = make_product("Trail One", category=category, brand=brand, is_active=True)
    second = make_product("Trail Two", category=category, brand=brand, is_active=True)
    make_product("Trail Hidden", category=category, brand=brand)
    make_product("Road One", category=category, brand=brand, is_active=True)
    make_product("Trail Casual", brand=brand, is_active=True)
    make_product("Trail Other Brand", category=category, is_active=True)
    make_variant(first)
    make_variant(second, stock=0)
    image = make_image(first, 0, is_default=True)
    filters = {"q": "tRaIl", "category": category.slug, "brand": brand.slug, "limit": 1}

    assert first.created_at == second.created_at
    items = []
    for offset in (0, 1):
        response = client.get("/products", params={**filters, "offset": offset})
        assert response.status_code == 200
        page = response.json()
        assert (page["total"], page["limit"], page["offset"]) == (2, 1, offset)
        items.extend(page["items"])

    assert [item["id"] for item in items] == [
        str(product.id) for product in sorted((first, second), key=lambda row: row.id, reverse=True)
    ]
    by_slug = {item["slug"]: item for item in items}
    assert by_slug[first.slug] == {
        "id": str(first.id),
        "name": first.name,
        "slug": first.slug,
        "price_idr": first.price_idr,
        "brand": {"id": str(brand.id), "name": brand.name, "slug": brand.slug},
        "category": {"id": str(category.id), "name": category.name, "slug": category.slug},
        "in_stock": True,
        "default_image_url": f"{FAKE_ASSET_BASE_URL}/{image.object_key}",
    }
    assert by_slug[second.slug]["in_stock"] is False
    assert by_slug[second.slug]["default_image_url"] is None
    assert "trail-hidden" not in {item["slug"] for item in client.get("/products").json()["items"]}


@pytest.mark.parametrize("field", ["category", "brand"])
def test_products_unknown_filter_returns_empty_page(client: TestClient, field: str) -> None:
    """CAT-3: unknown filter slugs are valid filters."""
    response = client.get("/products", params={field: "unknown"})

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_product_detail_orders_images_and_variants(
    client: TestClient, make_product: MakeProduct, make_image: MakeImage, make_variant: MakeVariant
) -> None:
    """CAT-4: detail adds public variants, gallery and description to the list item."""
    product = make_product(is_active=True, description="Sepatu lari")
    default_image = make_image(product, 1, is_default=True)
    first_image = make_image(product, 0)
    large = make_variant(product, size_eu=43)
    black = make_variant(product, size_eu=41, color="Hitam")
    white = make_variant(product, size_eu=41, color="Putih", stock=0)

    response = client.get(f"/products/{product.slug}")

    assert response.status_code == 200
    item = client.get("/products").json()["items"][0]
    assert response.json() == {
        **item,
        "description": "Sepatu lari",
        "images": [
            {
                "id": str(image.id),
                "url": f"{FAKE_ASSET_BASE_URL}/{image.object_key}",
                "position": image.position,
                "is_default": image.is_default,
            }
            for image in (first_image, default_image)
        ],
        "variants": [
            {
                "id": str(variant.id),
                "size_eu": variant.size_eu,
                "color": variant.color,
                "stock": variant.stock,
            }
            for variant in (black, white, large)
        ],
    }


def test_product_detail_hides_inactive_and_unknown_products(
    client: TestClient, make_product: MakeProduct
) -> None:
    """CAT-4: inactive and unknown products have the same public outcome."""
    product = make_product()
    for slug in (product.slug, "missing"):
        response = client.get(f"/products/{slug}")
        assert response.status_code == 404
        assert response.json()["code"] == "PRODUCT_NOT_FOUND"
