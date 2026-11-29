from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.core.db import get_session
from app.core.deps import require_role
from app.core.errors import COMMON_RESPONSES, error_responses
from app.models import Role, User
from app.schemas.cart import CartItemCreate, CartItemUpdate, CartOut
from app.services import cart as service
from app.services.storage import StorageService, get_storage_service

router = APIRouter(
    prefix="/cart",
    tags=["cart"],
    responses={
        **COMMON_RESPONSES,
        **error_responses((401, "UNAUTHENTICATED"), (403, "FORBIDDEN")),
    },
)

CustomerDep = Annotated[User, Depends(require_role(Role.CUSTOMER))]
SessionDep = Annotated[Session, Depends(get_session)]
StorageDep = Annotated[StorageService, Depends(get_storage_service)]

_ITEM_NOT_FOUND = (404, "CART_ITEM_NOT_FOUND")
_INSUFFICIENT_STOCK = (409, "INSUFFICIENT_STOCK")


@router.get("")
def get_cart(customer: CustomerDep, session: SessionDep, storage: StorageDep) -> CartOut:
    """CART-1: get the customer's cart with current availability and totals."""
    return service.get_cart(session, storage, customer.id)


@router.post(
    "/items",
    responses=error_responses(
        (404, "VARIANT_NOT_FOUND"), (409, "PRODUCT_UNAVAILABLE"), _INSUFFICIENT_STOCK
    ),
)
def add_item(
    body: CartItemCreate, customer: CustomerDep, session: SessionDep, storage: StorageDep
) -> CartOut:
    """CART-2: add a variant or increase its existing quantity."""
    return service.add_item(session, storage, customer.id, body.variant_id, body.quantity)


@router.patch("/items/{item_id}", responses=error_responses(_ITEM_NOT_FOUND, _INSUFFICIENT_STOCK))
def update_item(
    item_id: UUID,
    body: CartItemUpdate,
    customer: CustomerDep,
    session: SessionDep,
    storage: StorageDep,
) -> CartOut:
    """CART-3: replace the quantity of an item in the customer's cart."""
    return service.update_item(session, storage, customer.id, item_id, body.quantity)


@router.delete("/items/{item_id}", responses=error_responses(_ITEM_NOT_FOUND))
def delete_item(
    item_id: UUID, customer: CustomerDep, session: SessionDep, storage: StorageDep
) -> CartOut:
    """CART-4: remove an item from the customer's cart."""
    return service.delete_item(session, storage, customer.id, item_id)
