"""Customer cart operations (CART-1 through CART-4)."""

from uuid import UUID

from sqlalchemy import and_
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, select

from app.core.errors import AppError
from app.models import Cart, CartItem, Product, ProductImage, ProductVariant
from app.schemas.cart import CartItemOut, CartOut
from app.schemas.public_catalog import ProductSummary, PublicVariant
from app.services.storage import StorageService


def _cart(session: Session, user_id: UUID, *, lock: bool) -> Cart:
    statement = select(Cart).where(Cart.user_id == user_id)
    if lock:
        statement = statement.with_for_update()
    cart = session.exec(statement).one_or_none()
    if cart is not None:
        return cart

    # Concurrent first access can discover the same missing row.
    session.execute(
        insert(Cart).values(user_id=user_id).on_conflict_do_nothing(index_elements=["user_id"])
    )
    return session.exec(statement).one()


def _cart_response(session: Session, storage: StorageService, cart_id: UUID) -> CartOut:
    rows = session.exec(
        select(CartItem, ProductVariant, Product, ProductImage.object_key)
        .select_from(CartItem)
        .join(ProductVariant, col(ProductVariant.id) == CartItem.variant_id)
        .join(Product, col(Product.id) == ProductVariant.product_id)
        .outerjoin(
            ProductImage,
            and_(ProductImage.product_id == Product.id, col(ProductImage.is_default)),
        )
        .where(CartItem.cart_id == cart_id)
        .order_by(col(CartItem.created_at), col(CartItem.id))
    ).all()

    items = [
        CartItemOut(
            id=item.id,
            quantity=item.quantity,
            variant=PublicVariant.model_validate(variant, from_attributes=True),
            product=ProductSummary(
                id=product.id,
                name=product.name,
                slug=product.slug,
                price_idr=product.price_idr,
                default_image_url=storage.public_url(default_key) if default_key else None,
            ),
            available=product.is_active and item.quantity <= variant.stock,
            line_total_idr=item.quantity * product.price_idr,
        )
        for item, variant, product, default_key in rows
    ]
    return CartOut(
        items=items,
        subtotal_idr=sum(item.line_total_idr for item in items if item.available),
    )


def _finish(session: Session, storage: StorageService, cart_id: UUID) -> CartOut:
    response = _cart_response(session, storage, cart_id)
    session.commit()
    return response


def _check_stock(quantity: int, stock: int) -> None:
    if quantity > stock:
        raise AppError(409, "INSUFFICIENT_STOCK", "Requested quantity exceeds stock.")


def _item_not_found() -> AppError:
    return AppError(404, "CART_ITEM_NOT_FOUND", "Cart item not found.")


def _existing_cart_for_update(session: Session, user_id: UUID) -> Cart:
    cart = session.exec(select(Cart).where(Cart.user_id == user_id).with_for_update()).one_or_none()
    if cart is None:
        raise _item_not_found()
    return cart


def get_cart(session: Session, storage: StorageService, user_id: UUID) -> CartOut:
    cart = _cart(session, user_id, lock=False)
    return _finish(session, storage, cart.id)


def add_item(
    session: Session, storage: StorageService, user_id: UUID, variant_id: UUID, quantity: int
) -> CartOut:
    cart = _cart(session, user_id, lock=True)
    row = session.exec(
        select(ProductVariant, Product.is_active)
        .select_from(ProductVariant)
        .join(Product, col(Product.id) == ProductVariant.product_id)
        .where(ProductVariant.id == variant_id)
        # Prevent deletion until the cart item write completes.
        .with_for_update(read=True, key_share=True, of=ProductVariant)
    ).one_or_none()
    if row is None:
        raise AppError(404, "VARIANT_NOT_FOUND", "Variant not found.")
    variant, is_active = row
    if not is_active:
        raise AppError(409, "PRODUCT_UNAVAILABLE", "Product is inactive.")

    item = session.exec(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.variant_id == variant.id)
    ).one_or_none()
    if item is None:
        item = CartItem(cart_id=cart.id, variant_id=variant.id, quantity=0)
    _check_stock(item.quantity + quantity, variant.stock)
    item.quantity += quantity
    session.add(item)
    return _finish(session, storage, cart.id)


def update_item(
    session: Session, storage: StorageService, user_id: UUID, item_id: UUID, quantity: int
) -> CartOut:
    cart = _existing_cart_for_update(session, user_id)
    row = session.exec(
        select(CartItem, ProductVariant.stock)
        .select_from(CartItem)
        .join(ProductVariant, col(ProductVariant.id) == CartItem.variant_id)
        .where(CartItem.cart_id == cart.id, CartItem.id == item_id)
        .with_for_update(read=True, key_share=True, of=ProductVariant)
    ).one_or_none()
    if row is None:
        raise _item_not_found()
    item, stock = row
    _check_stock(quantity, stock)
    item.quantity = quantity
    return _finish(session, storage, cart.id)


def delete_item(session: Session, storage: StorageService, user_id: UUID, item_id: UUID) -> CartOut:
    cart = _existing_cart_for_update(session, user_id)
    item = session.exec(
        select(CartItem)
        .where(CartItem.cart_id == cart.id, CartItem.id == item_id)
        .with_for_update()
    ).one_or_none()
    if item is None:
        raise _item_not_found()
    session.delete(item)
    return _finish(session, storage, cart.id)
