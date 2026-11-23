from collections.abc import Iterator

from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, create_engine

from app.core.config import get_settings

engine: Engine = create_engine(get_settings().database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


def violated_constraint(exc: IntegrityError) -> str | None:
    """Name of the constraint or unique index behind an IntegrityError (psycopg 3)."""
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None)
