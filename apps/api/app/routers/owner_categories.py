from uuid import UUID

from fastapi import status

from app.core.errors import error_responses
from app.routers.owner_common import SessionDep, owner_router
from app.schemas.catalog import CategoryRequest, OwnerCategoryOut
from app.services import categories as service

router = owner_router("owner-categories")


@router.get("/categories")
def list_categories(session: SessionDep) -> list[OwnerCategoryOut]:
    """OCAT-1: all categories with product counts, sorted by name."""
    return service.list_categories(session)


@router.post(
    "/categories",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses((409, "CATEGORY_NAME_TAKEN")),
)
def create_category(body: CategoryRequest, session: SessionDep) -> OwnerCategoryOut:
    """OCAT-2: create a category."""
    return service.create_category(session, name=body.name)


@router.patch(
    "/categories/{id}",
    responses=error_responses((404, "CATEGORY_NOT_FOUND"), (409, "CATEGORY_NAME_TAKEN")),
)
def update_category(id: UUID, body: CategoryRequest, session: SessionDep) -> OwnerCategoryOut:
    """OCAT-3: rename a category; the slug regenerates."""
    return service.update_category(session, id, name=body.name)


@router.delete(
    "/categories/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses((404, "CATEGORY_NOT_FOUND"), (409, "CATEGORY_IN_USE")),
)
def delete_category(id: UUID, session: SessionDep) -> None:
    """OCAT-4: delete a category that has no products."""
    service.delete_category(session, id)
