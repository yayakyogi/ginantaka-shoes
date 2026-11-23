"""Slug generation (docs/data-model.md: slugs are unique, suffixed `-2`, `-3`… on collision)."""

import re
import unicodedata
from uuid import UUID

from sqlmodel import Session, col, or_, select

from app.models import Brand, Category, Product

SluggedModel = type[Category] | type[Brand] | type[Product]

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str, *, fallback: str) -> str:
    """Lowercase ASCII words joined by single hyphens. `fallback` if nothing is left."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = _NON_ALNUM.sub("-", ascii_text.lower()).strip("-")
    return slug or fallback


def unique_slug(
    session: Session,
    model: SluggedModel,
    name: str,
    *,
    fallback: str,
    exclude_id: UUID | None = None,
) -> str:
    """Slug for `name` that no other row of `model` uses.

    `exclude_id` is the row being renamed, so it never collides with its own slug.
    The unique index on `slug` is the final guard against concurrent inserts.
    """
    base = slugify(name, fallback=fallback)
    slug_column = col(model.slug)
    # `base` contains only [a-z0-9-], so it has no LIKE wildcards to escape.
    statement = select(slug_column).where(or_(slug_column == base, slug_column.like(f"{base}-%")))
    if exclude_id is not None:
        statement = statement.where(col(model.id) != exclude_id)
    taken = set(session.exec(statement).all())

    if base not in taken:
        return base
    suffix = 2
    while f"{base}-{suffix}" in taken:
        suffix += 1
    return f"{base}-{suffix}"
