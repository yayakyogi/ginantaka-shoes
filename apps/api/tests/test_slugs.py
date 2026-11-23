"""Slug generation (PLAN Phase 2 deliverable 2; data-model: slugs unique, `-2`, `-3`… suffixes)."""

from sqlmodel import Session

from app.core.slugs import slugify, unique_slug
from app.models import Category, Product
from tests.conftest import MakeCategory, MakeProduct


def test_slugify_lowercases_and_hyphenates() -> None:
    """OPRD-2: slugs are lowercase words joined by single hyphens."""
    assert slugify("Air Max 90", fallback="x") == "air-max-90"
    assert slugify("  Nike   Air -- Force 1!! ", fallback="x") == "nike-air-force-1"
    assert slugify("Sepatu_Lari/Pria", fallback="x") == "sepatu-lari-pria"


def test_slugify_transliterates_accents() -> None:
    """OPRD-2: accented letters become ASCII."""
    assert slugify("Café Crème", fallback="x") == "cafe-creme"


def test_slugify_uses_fallback_when_nothing_is_left() -> None:
    """OPRD-2: a name with no ASCII letters or digits still gets a non-empty slug."""
    assert slugify("!!!", fallback="product") == "product"
    assert slugify("运动鞋", fallback="category") == "category"


def test_unique_slug_returns_base_when_free(session: Session) -> None:
    """OPRD-2: an unused slug is returned as is."""
    assert unique_slug(session, Product, "Air Max 90", fallback="product") == "air-max-90"


def test_unique_slug_adds_numbered_suffix_on_collision(
    session: Session, make_product: MakeProduct
) -> None:
    """OPRD-2: collisions get `-2`, then `-3`, skipping taken suffixes."""
    make_product(name="Air Max 90", slug="air-max-90")
    assert unique_slug(session, Product, "Air Max 90", fallback="product") == "air-max-90-2"

    make_product(name="Air Max 90 b", slug="air-max-90-2")
    assert unique_slug(session, Product, "AIR MAX 90", fallback="product") == "air-max-90-3"


def test_unique_slug_ignores_unrelated_slugs_sharing_a_prefix(
    session: Session, make_product: MakeProduct
) -> None:
    """OPRD-2: `air-max-90-pro` is not a collision for `air-max-90`."""
    make_product(name="Air Max 90 Pro", slug="air-max-90-pro")
    assert unique_slug(session, Product, "Air Max 90", fallback="product") == "air-max-90"


def test_unique_slug_excludes_the_row_being_renamed(
    session: Session, make_category: MakeCategory
) -> None:
    """OCAT-3: renaming a row to a name with the same slug keeps its own slug."""
    category = make_category(name="Sneakers", slug="sneakers")
    assert (
        unique_slug(session, Category, "SNEAKERS", fallback="category", exclude_id=category.id)
        == "sneakers"
    )
