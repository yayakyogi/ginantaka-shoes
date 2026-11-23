"""Owner categories: OCAT-1 … OCAT-4. 401/403 tests live in test_owner_auth.py."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Category
from tests.conftest import MakeCategory, MakeProduct

H = dict[str, str]


# --- OCAT-1: list ---------------------------------------------------------------------


def test_list_categories_sorted_by_name_with_product_count(
    client: TestClient, owner_headers: H, make_category: MakeCategory, make_product: MakeProduct
) -> None:
    """OCAT-1: all categories {id, name, slug, product_count}, sorted by name."""
    running = make_category(name="Running")
    boots = make_category(name="boots")
    make_category(name="Sandal")
    make_product(name="A", category=running)
    make_product(name="B", category=running, is_active=True)
    make_product(name="C", category=boots)

    response = client.get("/owner/categories", headers=owner_headers)

    assert response.status_code == 200
    assert response.json() == [
        {"id": str(boots.id), "name": "boots", "slug": "boots", "product_count": 1},
        {"id": str(running.id), "name": "Running", "slug": "running", "product_count": 2},
        {"id": response.json()[2]["id"], "name": "Sandal", "slug": "sandal", "product_count": 0},
    ]


def test_list_categories_empty(client: TestClient, owner_headers: H) -> None:
    """OCAT-1: no categories → empty list (not paginated)."""
    response = client.get("/owner/categories", headers=owner_headers)

    assert response.status_code == 200
    assert response.json() == []


# --- OCAT-2: create -------------------------------------------------------------------


def test_create_category_generates_slug(
    client: TestClient, owner_headers: H, session: Session
) -> None:
    """OCAT-2: 201 with the category; name is trimmed and the slug generated."""
    response = client.post(
        "/owner/categories", json={"name": "  Sepatu Lari  "}, headers=owner_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "Sepatu Lari",
        "slug": "sepatu-lari",
        "product_count": 0,
    }
    assert UUID(body["id"]).version == 4
    assert session.get(Category, UUID(body["id"])) is not None


def test_create_category_duplicate_name_is_case_insensitive(
    client: TestClient, owner_headers: H, make_category: MakeCategory
) -> None:
    """OCAT-2: duplicate name, any case → 409 CATEGORY_NAME_TAKEN."""
    make_category(name="Sneakers")

    response = client.post("/owner/categories", json={"name": "SNEAKERS "}, headers=owner_headers)

    assert response.status_code == 409
    assert response.json()["code"] == "CATEGORY_NAME_TAKEN"


def test_create_category_slug_collision_gets_suffix(
    client: TestClient, owner_headers: H, make_category: MakeCategory
) -> None:
    """OCAT-2: different names with the same slug get a numbered suffix."""
    make_category(name="Sneakers", slug="sneakers")

    response = client.post("/owner/categories", json={"name": "Sneakers!"}, headers=owner_headers)

    assert response.status_code == 201
    assert response.json()["slug"] == "sneakers-2"


@pytest.mark.parametrize("name", ["", "   ", "x" * 51])
def test_create_category_invalid_name_returns_422(
    client: TestClient, owner_headers: H, name: str
) -> None:
    """OCAT-2: name must be 1–50 characters after trimming → 422 VALIDATION_ERROR."""
    response = client.post("/owner/categories", json={"name": name}, headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["fields"][0]["field"] == "name"


# --- OCAT-3: update -------------------------------------------------------------------


def test_update_category_renames_and_regenerates_slug(
    client: TestClient, owner_headers: H, make_category: MakeCategory, make_product: MakeProduct
) -> None:
    """OCAT-3: rename regenerates the slug; product_count is returned."""
    category = make_category(name="Sneaker")
    make_product(category=category)

    response = client.patch(
        f"/owner/categories/{category.id}", json={"name": "Sneakers Pria"}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": str(category.id),
        "name": "Sneakers Pria",
        "slug": "sneakers-pria",
        "product_count": 1,
    }


def test_update_category_case_only_change_keeps_slug(
    client: TestClient, owner_headers: H, make_category: MakeCategory
) -> None:
    """OCAT-3: renaming to the same name in another case is not a duplicate of itself."""
    category = make_category(name="sneakers")

    response = client.patch(
        f"/owner/categories/{category.id}", json={"name": "Sneakers"}, headers=owner_headers
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Sneakers"
    assert response.json()["slug"] == "sneakers"


def test_update_category_duplicate_name_returns_409(
    client: TestClient, owner_headers: H, make_category: MakeCategory
) -> None:
    """OCAT-3: same duplicate rule as create → 409 CATEGORY_NAME_TAKEN."""
    make_category(name="Boots")
    category = make_category(name="Sandal")

    response = client.patch(
        f"/owner/categories/{category.id}", json={"name": "boots"}, headers=owner_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "CATEGORY_NAME_TAKEN"


def test_update_unknown_category_returns_404(client: TestClient, owner_headers: H) -> None:
    """OCAT-3: unknown id → 404 CATEGORY_NOT_FOUND."""
    response = client.patch(
        f"/owner/categories/{uuid4()}", json={"name": "X"}, headers=owner_headers
    )

    assert response.status_code == 404
    assert response.json()["code"] == "CATEGORY_NOT_FOUND"


def test_update_category_malformed_id_returns_422(client: TestClient, owner_headers: H) -> None:
    """OCAT-3 (ADR 0007): a malformed id → 422 VALIDATION_ERROR."""
    response = client.patch("/owner/categories/42", json={"name": "X"}, headers=owner_headers)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


# --- OCAT-4: delete -------------------------------------------------------------------


def test_delete_category(
    client: TestClient, owner_headers: H, make_category: MakeCategory, session: Session
) -> None:
    """OCAT-4: 204 and the category is gone."""
    category = make_category()

    response = client.delete(f"/owner/categories/{category.id}", headers=owner_headers)

    assert response.status_code == 204
    session.expire_all()
    assert session.exec(select(Category)).all() == []


def test_delete_category_in_use_returns_409(
    client: TestClient,
    owner_headers: H,
    make_category: MakeCategory,
    make_product: MakeProduct,
    session: Session,
) -> None:
    """OCAT-4: a category with products → 409 CATEGORY_IN_USE, nothing deleted."""
    category = make_category()
    make_product(category=category)

    response = client.delete(f"/owner/categories/{category.id}", headers=owner_headers)

    assert response.status_code == 409
    assert response.json()["code"] == "CATEGORY_IN_USE"
    session.expire_all()
    assert session.get(Category, category.id) is not None


def test_delete_unknown_category_returns_404(client: TestClient, owner_headers: H) -> None:
    """OCAT-4: unknown id → 404 CATEGORY_NOT_FOUND."""
    response = client.delete(f"/owner/categories/{uuid4()}", headers=owner_headers)

    assert response.status_code == 404
    assert response.json()["code"] == "CATEGORY_NOT_FOUND"
