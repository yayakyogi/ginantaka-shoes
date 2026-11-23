from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine
from sqlmodel import Session

from app.core.config import API_ROOT, get_settings
from app.core.db import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Brand, Category, Product, ProductImage, ProductVariant, User
from app.services.email import get_email_service
from app.services.storage import get_storage_service
from tests.fakes import InMemoryEmailService, InMemoryStorageService

DEFAULT_PASSWORD = "correct-horse-battery"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Engine for TEST_DATABASE_URL, migrated to head once per test run."""
    url = get_settings().test_database_url
    if not url:
        pytest.fail("TEST_DATABASE_URL is not set (see apps/api/.env.example)")

    alembic_cfg = Config(str(Path(API_ROOT) / "alembic.ini"))
    alembic_cfg.attributes["database_url"] = url
    command.upgrade(alembic_cfg, "head")

    test_engine = create_engine(url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    """One connection per test, wrapped in a transaction that is always rolled back."""
    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            yield conn
        finally:
            transaction.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    """Session bound to the test transaction. Commits become savepoints."""
    with Session(bind=connection, join_transaction_mode="create_savepoint") as db_session:
        yield db_session


@pytest.fixture
def email_outbox() -> InMemoryEmailService:
    """In-memory email backend; every sent message lands in `.messages`."""
    return InMemoryEmailService()


@pytest.fixture
def storage() -> InMemoryStorageService:
    """In-memory object storage; replaces R2 in every test (ADR 0004)."""
    return InMemoryStorageService()


@pytest.fixture
def client(
    session: Session, email_outbox: InMemoryEmailService, storage: InMemoryStorageService
) -> Iterator[TestClient]:
    """HTTP client whose requests share the test's rolled-back session."""
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_email_service] = lambda: email_outbox
    app.dependency_overrides[get_storage_service] = lambda: storage
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


MakeUser = Callable[..., User]


@pytest.fixture
def make_user(session: Session) -> MakeUser:
    """Insert a user directly (bypassing the API) and return it."""

    def _make_user(
        email: str = "customer@example.com",
        password: str = DEFAULT_PASSWORD,
        name: str = "Budi",
        role: str = "customer",
    ) -> User:
        user = User(email=email, password_hash=hash_password(password), name=name, role=role)
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    return _make_user


@pytest.fixture
def customer(make_user: MakeUser) -> User:
    return make_user()


@pytest.fixture
def owner(make_user: MakeUser) -> User:
    return make_user(email="owner@example.com", name="Pemilik", role="owner")


def auth_header(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


# --- Catalog factories (insert directly, bypassing the API) ---------------------------


@pytest.fixture
def owner_headers(owner: User) -> dict[str, str]:
    return auth_header(owner)


@pytest.fixture
def customer_headers(customer: User) -> dict[str, str]:
    return auth_header(customer)


MakeCategory = Callable[..., Category]
MakeBrand = Callable[..., Brand]
MakeProduct = Callable[..., Product]
MakeVariant = Callable[..., ProductVariant]
MakeImage = Callable[..., ProductImage]


@pytest.fixture
def make_category(session: Session) -> MakeCategory:
    def _make(name: str = "Sneakers", slug: str | None = None) -> Category:
        category = Category(name=name, slug=slug or name.lower().replace(" ", "-"))
        session.add(category)
        session.commit()
        session.refresh(category)
        return category

    return _make


@pytest.fixture
def make_brand(session: Session) -> MakeBrand:
    def _make(name: str = "Nike", slug: str | None = None, logo_key: str | None = None) -> Brand:
        brand = Brand(name=name, slug=slug or name.lower().replace(" ", "-"), logo_key=logo_key)
        session.add(brand)
        session.commit()
        session.refresh(brand)
        return brand

    return _make


@pytest.fixture
def make_product(
    session: Session, make_category: MakeCategory, make_brand: MakeBrand
) -> MakeProduct:
    defaults: dict[str, object] = {}

    def _make(
        name: str = "Air Max 90",
        slug: str | None = None,
        price_idr: int = 1_500_000,
        category: Category | None = None,
        brand: Brand | None = None,
        is_active: bool = False,
        description: str | None = None,
    ) -> Product:
        if category is None:
            if "category" not in defaults:
                defaults["category"] = make_category()
            category = defaults["category"]  # type: ignore[assignment]
        if brand is None:
            if "brand" not in defaults:
                defaults["brand"] = make_brand()
            brand = defaults["brand"]  # type: ignore[assignment]
        assert category is not None and brand is not None
        product = Product(
            name=name,
            slug=slug or name.lower().replace(" ", "-"),
            description=description,
            price_idr=price_idr,
            category_id=category.id,
            brand_id=brand.id,
            is_active=is_active,
        )
        session.add(product)
        session.commit()
        session.refresh(product)
        return product

    return _make


@pytest.fixture
def make_variant(session: Session) -> MakeVariant:
    def _make(
        product: Product,
        size_eu: int = 42,
        color: str = "Hitam",
        sku: str | None = None,
        stock: int = 5,
    ) -> ProductVariant:
        variant = ProductVariant(
            product_id=product.id,
            size_eu=size_eu,
            color=color,
            sku=sku or f"SKU-{product.slug}-{size_eu}-{color}",
            stock=stock,
        )
        session.add(variant)
        session.commit()
        session.refresh(variant)
        return variant

    return _make


@pytest.fixture
def make_image(session: Session, storage: InMemoryStorageService) -> MakeImage:
    """Insert an image row and put its object in fake storage."""

    def _make(product: Product, position: int, is_default: bool = False) -> ProductImage:
        key = storage.put(f"products/{product.id}/{uuid4()}.jpg")
        image = ProductImage(
            product_id=product.id, object_key=key, position=position, is_default=is_default
        )
        session.add(image)
        session.commit()
        session.refresh(image)
        return image

    return _make
