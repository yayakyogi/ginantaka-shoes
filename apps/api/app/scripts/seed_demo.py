"""CMD-2: insert demo catalog records in the local development database."""

import sys
from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlmodel import Session, col, func, or_, select

from app.core.config import get_settings
from app.core.slugs import unique_slug
from app.models import Brand, Category, Product, ProductVariant


class SeedDemoError(Exception):
    pass


def require_local_database(database_url: str) -> URL:
    message = "Demo data requires PostgreSQL on loopback port 5432 with database ginantaka_shoes."
    try:
        url = make_url(database_url)
    except (ArgumentError, ValueError):
        raise SeedDemoError(message) from None
    if (
        url.drivername != "postgresql+psycopg"
        or url.host not in {"localhost", "127.0.0.1", "::1"}
        or url.port not in {None, 5432}
        or url.database != "ginantaka_shoes"
        or url.query
    ):
        raise SeedDemoError(message)
    return url.set(port=5432)


def _demo_id(value: int) -> UUID:
    return UUID(f"1d906bfa-2efa-4eb2-8e6a-{value:012x}")


def _taxonomy(session: Session, record: Brand | Category) -> UUID:
    model = type(record)
    existing = (
        session.get(model, record.id)
        or session.exec(
            select(model).where(func.lower(model.name) == func.lower(record.name))
        ).first()
    )
    if existing is not None:
        return existing.id
    record.slug = unique_slug(session, model, record.name, fallback="demo")
    session.add(record)
    session.flush()
    return record.id


def _seed_product(session: Session, product: Product, variants: list[ProductVariant]) -> None:
    if session.get(Product, product.id) is None:
        product.slug = unique_slug(session, Product, product.name, fallback="demo-product")
        session.add(product)
        session.flush()
    for variant in variants:
        exists = session.exec(
            select(ProductVariant.id).where(
                or_(
                    ProductVariant.id == variant.id,
                    ProductVariant.sku == variant.sku,
                    (col(ProductVariant.product_id) == variant.product_id)
                    & (col(ProductVariant.size_eu) == variant.size_eu)
                    & (col(ProductVariant.color) == variant.color),
                )
            )
        ).first()
        if exists is None:
            session.add(variant)


def seed_demo(session: Session) -> None:
    sneakers = _taxonomy(session, Category(id=_demo_id(1), name="Sneakers", slug=""))
    boots = _taxonomy(session, Category(id=_demo_id(2), name="Boots", slug=""))
    city = _taxonomy(session, Brand(id=_demo_id(3), name="Demo Kota", slug=""))
    trail = _taxonomy(session, Brand(id=_demo_id(4), name="Demo Rimba", slug=""))

    city_shoe = Product(
        id=_demo_id(5),
        name="Sneakers Kota",
        slug="",
        price_idr=450_000,
        category_id=sneakers,
        brand_id=city,
        is_active=True,
    )
    trail_boot = Product(
        id=_demo_id(6),
        name="Boots Rimba",
        slug="",
        price_idr=650_000,
        category_id=boots,
        brand_id=trail,
        is_active=True,
    )
    _seed_product(
        session,
        city_shoe,
        [
            ProductVariant(
                id=_demo_id(7),
                product_id=city_shoe.id,
                size_eu=40,
                color="Hitam",
                sku="DEMO-KOTA-40-HITAM",
                stock=8,
            ),
            ProductVariant(
                id=_demo_id(8),
                product_id=city_shoe.id,
                size_eu=42,
                color="Putih",
                sku="DEMO-KOTA-42-PUTIH",
                stock=5,
            ),
        ],
    )
    _seed_product(
        session,
        trail_boot,
        [
            ProductVariant(
                id=_demo_id(9),
                product_id=trail_boot.id,
                size_eu=41,
                color="Cokelat",
                sku="DEMO-RIMBA-41-COKELAT",
                stock=0,
            ),
        ],
    )
    session.commit()


def main() -> None:
    try:
        url = require_local_database(get_settings().database_url)
    except SeedDemoError as exc:
        sys.exit(f"seed-demo failed: {exc}")

    # Pin the loopback address so libpq's PGHOSTADDR cannot override the target.
    hostaddr = "::1" if url.host == "::1" else "127.0.0.1"
    engine = create_engine(url, connect_args={"hostaddr": hostaddr})
    try:
        with Session(engine) as session:
            seed_demo(session)
    finally:
        engine.dispose()
    print("Demo catalog ready.")


if __name__ == "__main__":
    main()
