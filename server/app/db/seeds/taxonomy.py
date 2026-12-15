"""Verified official arXiv category taxonomy seeder."""

import json
from pathlib import Path
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.paper import Category

DEFAULT_TAXONOMY_PATH = (
    Path(__file__).resolve().parents[4] / "database" / "seeds" / "arxiv_taxonomy.json"
)


def load_taxonomy_records(seed_path: Path | None = None) -> list[dict[str, Any]]:
    """Load verified official arXiv categories from JSON seed file."""
    path = seed_path or DEFAULT_TAXONOMY_PATH
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list) or not data:
        raise ValueError(f"Taxonomy seed file {path} must contain a non-empty list.")
    return data


async def seed_categories(session: AsyncSession, seed_path: Path | None = None) -> int:
    """Idempotently upsert official arXiv categories into the categories table."""
    records = load_taxonomy_records(seed_path)
    stmt = insert(Category).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Category.code],
        set_={
            "archive": stmt.excluded.archive,
            "group_name": stmt.excluded.group_name,
            "name": stmt.excluded.name,
            "description": stmt.excluded.description,
            "is_active": stmt.excluded.is_active,
        },
    )
    await session.execute(stmt)
    return len(records)
