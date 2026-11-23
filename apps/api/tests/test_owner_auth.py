"""Every /owner/* endpoint returns 401 without a token and 403 for a customer (AGENTS rule 5).

Auth runs before validation and lookup: requests use random ids and no body, so a 422 or 404
here would mean the role check ran too late.
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

OWNER_ENDPOINTS: list[tuple[str, str, str]] = [
    ("OCAT-1", "GET", "/owner/categories"),
    ("OCAT-2", "POST", "/owner/categories"),
    ("OCAT-3", "PATCH", "/owner/categories/{id}"),
    ("OCAT-4", "DELETE", "/owner/categories/{id}"),
    ("OBRD-1", "GET", "/owner/brands"),
    ("OBRD-2", "POST", "/owner/brands"),
    ("OBRD-3", "PATCH", "/owner/brands/{id}"),
    ("OBRD-4", "DELETE", "/owner/brands/{id}"),
    ("OBRD-5", "POST", "/owner/brands/{id}/logo/upload-url"),
    ("OBRD-6", "PUT", "/owner/brands/{id}/logo"),
    ("OBRD-7", "DELETE", "/owner/brands/{id}/logo"),
    ("OPRD-1", "GET", "/owner/products"),
    ("OPRD-2", "POST", "/owner/products"),
    ("OPRD-3", "GET", "/owner/products/{id}"),
    ("OPRD-4", "PATCH", "/owner/products/{id}"),
    ("OPRD-5", "DELETE", "/owner/products/{id}"),
    ("OVAR-1", "POST", "/owner/products/{id}/variants"),
    ("OVAR-2", "PATCH", "/owner/variants/{variant_id}"),
    ("OVAR-3", "DELETE", "/owner/variants/{variant_id}"),
    ("OIMG-1", "POST", "/owner/products/{id}/images/upload-url"),
    ("OIMG-2", "POST", "/owner/products/{id}/images"),
    ("OIMG-3", "PATCH", "/owner/products/{id}/images/{image_id}/default"),
    ("OIMG-4", "PATCH", "/owner/products/{id}/images/order"),
    ("OIMG-5", "DELETE", "/owner/products/{id}/images/{image_id}"),
]


def _url(template: str) -> str:
    return template.format(id=uuid4(), variant_id=uuid4(), image_id=uuid4())


@pytest.mark.parametrize(("ac_id", "method", "path"), OWNER_ENDPOINTS)
def test_owner_endpoint_without_token_returns_401(
    client: TestClient, ac_id: str, method: str, path: str
) -> None:
    """OCAT/OBRD/OPRD/OVAR/OIMG (all): no token → 401 UNAUTHENTICATED."""
    response = client.request(method, _url(path))

    assert response.status_code == 401, ac_id
    assert response.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize(("ac_id", "method", "path"), OWNER_ENDPOINTS)
def test_owner_endpoint_with_customer_token_returns_403(
    client: TestClient, customer_headers: dict[str, str], ac_id: str, method: str, path: str
) -> None:
    """OCAT/OBRD/OPRD/OVAR/OIMG (all): customer token → 403 FORBIDDEN."""
    response = client.request(method, _url(path), headers=customer_headers)

    assert response.status_code == 403, ac_id
    assert response.json()["code"] == "FORBIDDEN"


def test_every_owner_route_is_covered_by_auth_tests() -> None:
    """AGENTS rule 5: the list above matches the app's /owner/* routes exactly."""
    routes = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        if path.startswith("/owner")
        for method in operations
    }

    assert routes == {(method, path) for _, method, path in OWNER_ENDPOINTS}
