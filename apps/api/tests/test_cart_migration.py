from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text

from app.core.config import API_ROOT


def test_upgrade_from_phase_two_preserves_catalog(engine: Engine) -> None:
    """CART-1, CART-2: the cart migration upgrades the existing catalog in place."""
    schema = f"cart_migration_{uuid4().hex}"
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    url = engine.url.update_query_dict({"options": f"-csearch_path={schema}"})
    migration_engine = create_engine(url)
    config = Config(str(Path(API_ROOT) / "alembic.ini"))
    config.attributes["database_url"] = url.render_as_string(hide_password=False)
    try:
        command.upgrade(config, "56a2abd8416b")
        with migration_engine.begin() as connection:
            connection.execute(
                text("INSERT INTO categories (name, slug) VALUES ('Boots', 'boots')")
            )
        command.upgrade(config, "head")
        assert {"carts", "cart_items"} <= set(inspect(migration_engine).get_table_names())
        with migration_engine.connect() as connection:
            assert connection.execute(text("SELECT name FROM categories")).scalar_one() == "Boots"
    finally:
        migration_engine.dispose()
        with engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
