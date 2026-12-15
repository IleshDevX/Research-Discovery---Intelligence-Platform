"""seed_arxiv_taxonomy

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15 11:21:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.db.seeds.taxonomy import load_taxonomy_records
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    records = load_taxonomy_records()
    categories_table = sa.table(
        "categories",
        sa.column("code", sa.String),
        sa.column("archive", sa.String),
        sa.column("group_name", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("is_active", sa.Boolean),
    )
    stmt = postgresql.insert(categories_table).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=["code"],
        set_={
            "archive": stmt.excluded.archive,
            "group_name": stmt.excluded.group_name,
            "name": stmt.excluded.name,
            "description": stmt.excluded.description,
            "is_active": stmt.excluded.is_active,
        },
    )
    op.execute(stmt)


def downgrade() -> None:
    records = load_taxonomy_records()
    codes = [r["code"] for r in records]
    categories_table = sa.table("categories", sa.column("code", sa.String))
    op.execute(categories_table.delete().where(categories_table.c.code.in_(codes)))
