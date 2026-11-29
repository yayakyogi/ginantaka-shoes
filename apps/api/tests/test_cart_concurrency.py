from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import Engine
from sqlmodel import Session

from app.models import Brand, Category, Product, ProductVariant, User
from app.services.cart import add_item, get_cart
from tests.fakes import InMemoryStorageService


def test_concurrent_adds_create_one_cart_and_accumulate(engine: Engine) -> None:
    """CART-1, CART-2: concurrent first writes share a single cart and item."""
    suffix = uuid4().hex
    user = User(
        email=f"{suffix}@example.com", name="Customer", password_hash="unused", role="customer"
    )
    category = Category(name=f"Category {suffix}", slug=f"category-{suffix}")
    brand = Brand(name=f"Brand {suffix}", slug=f"brand-{suffix}")
    product = Product(
        name="Concurrent test shoe",
        slug=f"shoe-{suffix}",
        category_id=category.id,
        brand_id=brand.id,
        price_idr=100_000,
        is_active=True,
    )
    variant = ProductVariant(
        product_id=product.id, size_eu=42, color="Hitam", sku=f"SKU-{suffix}", stock=5
    )
    user_id, variant_id = user.id, variant.id
    with Session(engine, expire_on_commit=False) as setup:
        setup.add_all([user, category, brand])
        setup.flush()
        setup.add(product)
        setup.flush()
        setup.add(variant)
        setup.commit()

    start = Barrier(2)

    def add() -> int:
        with Session(engine) as session:
            start.wait(timeout=5)
            cart = add_item(session, InMemoryStorageService(), user_id, variant_id, 1)
            return cart.items[0].quantity

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(add) for _ in range(2)]
            assert sorted(future.result(timeout=10) for future in futures) == [1, 2]
        with Session(engine) as session:
            cart = get_cart(session, InMemoryStorageService(), user_id)
            assert len(cart.items) == 1
            assert cart.items[0].quantity == 2
    finally:
        with Session(engine) as cleanup:
            cleanup.delete(user)
            cleanup.delete(product)
            cleanup.flush()
            cleanup.delete(category)
            cleanup.delete(brand)
            cleanup.commit()
