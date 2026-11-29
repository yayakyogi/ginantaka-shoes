import pytest
from sqlmodel import Session, select

from app.models import Brand, Category, Product, ProductImage, ProductVariant
from app.scripts.seed_demo import SeedDemoError, require_local_database, seed_demo


def test_seed_demo_is_idempotent_and_preserves_catalog_edits(session: Session) -> None:
    """CMD-2: reruns preserve demo identities and values edited by the owner."""
    seed_demo(session)
    categories = {row.id for row in session.exec(select(Category)).all()}
    brands = {row.id for row in session.exec(select(Brand)).all()}
    products = session.exec(select(Product)).all()
    variants = session.exec(select(ProductVariant)).all()
    assert categories and brands and products and variants
    assert all(product.is_active for product in products)
    assert {variant.stock > 0 for variant in variants} == {True, False}
    ids = {product.id for product in products}
    edited = products[0]
    edited.name = "Edited shoe"
    edited.price_idr = 200_000
    edited.is_active = False
    session.commit()

    seed_demo(session)

    assert {row.id for row in session.exec(select(Category)).all()} == categories
    assert {row.id for row in session.exec(select(Brand)).all()} == brands
    assert {row.id for row in session.exec(select(Product)).all()} == ids
    assert {row.id for row in session.exec(select(ProductVariant)).all()} == {
        variant.id for variant in variants
    }
    assert (edited.name, edited.price_idr, edited.is_active) == ("Edited shoe", 200_000, False)
    assert session.exec(select(ProductImage)).first() is None


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_seed_guard_accepts_the_local_compose_database(host: str) -> None:
    """CMD-2: the command recognizes a loopback target with the local database and port."""
    require_local_database(f"postgresql+psycopg://ginantaka@{host}:5432/ginantaka_shoes")


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://user@db.example:5432/ginantaka_shoes",
        "postgresql+psycopg://user@localhost:5432/ginantaka_shoes_test",
        "postgresql+psycopg://user@localhost:5433/ginantaka_shoes",
        "postgresql+psycopg://user@localhost:5432/ginantaka_shoes?host=db.example",
        "sqlite:///ginantaka_shoes",
    ],
)
def test_seed_guard_rejects_other_targets(url: str) -> None:
    """CMD-2: the command refuses other databases and connection overrides."""
    with pytest.raises(SeedDemoError):
        require_local_database(url)
