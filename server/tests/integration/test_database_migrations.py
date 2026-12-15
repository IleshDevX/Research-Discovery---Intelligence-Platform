"""Integration tests for Alembic migrations, pgvector, FTS, constraints, and seeding."""

import asyncio
import shutil
import tempfile
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pixeltable_pgserver as pgserver
import pytest
from alembic import command
from alembic.config import Config
from app.db.seeds.taxonomy import seed_categories
from app.db.session import create_session_factory, session_scope
from app.models import (
    Author,
    Category,
    LiteratureReview,
    Notification,
    Paper,
    PaperAuthor,
    PaperCategory,
    PaperEmbedding,
    PaperKeyword,
    PaperVersion,
    ReadingProgress,
    ReviewEntry,
    SavedPaper,
    Subscription,
    User,
    UserProfile,
)
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

SERVER_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def disposable_pg_uri() -> Iterator[str]:
    """Start a disposable PostgreSQL + pgvector instance for Phase 05 migration tests."""
    tmp_dir = tempfile.mkdtemp(prefix="arxiv_pg_test_")
    srv = pgserver.get_server(tmp_dir, cleanup_mode="stop")
    try:
        raw_uri = srv.get_uri()
        yield raw_uri.replace("postgresql://", "postgresql+asyncpg://", 1)
    finally:
        srv.cleanup()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def make_alembic_config(async_uri: str) -> Config:
    """Create an Alembic Config pointing at the disposable PostgreSQL database."""
    cfg = Config(str(SERVER_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(SERVER_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", async_uri)
    return cfg


@pytest.fixture(scope="module")
def migrated_db_uri(disposable_pg_uri: str) -> str:
    """Run upgrade -> downgrade -> upgrade synchronously and return the migrated DB URI."""
    cfg = make_alembic_config(disposable_pg_uri)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    return disposable_pg_uri


@pytest.fixture
async def migrated_engine(migrated_db_uri: str) -> AsyncIterator[AsyncEngine]:
    """Yield a function-scoped AsyncEngine bound to the migrated disposable database."""
    engine = create_async_engine(migrated_db_uri)
    try:
        yield engine
    finally:
        await engine.dispose()


def test_alembic_upgrade_downgrade_and_taxonomy_seed(disposable_pg_uri: str) -> None:
    """Verify full upgrade, clean downgrade (tables + enums dropped), and re-upgrade."""
    cfg = make_alembic_config(disposable_pg_uri)
    command.upgrade(cfg, "head")

    async def inspect_after_upgrade() -> tuple[set[str], int]:
        engine = create_async_engine(disposable_pg_uri)
        try:
            async with engine.connect() as conn:
                tables = {
                    row[0]
                    for row in (
                        await conn.execute(
                            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                        )
                    ).fetchall()
                }
                cat_count = (
                    await conn.execute(text("SELECT COUNT(*) FROM categories"))
                ).scalar_one()
                return tables, int(cat_count)
        finally:
            await engine.dispose()

    tables, cat_count = asyncio.run(inspect_after_upgrade())
    expected_tables = {
        "alembic_version",
        "users",
        "user_profiles",
        "refresh_tokens",
        "papers",
        "paper_versions",
        "authors",
        "paper_authors",
        "categories",
        "paper_categories",
        "paper_keywords",
        "paper_embeddings",
        "search_history",
        "research_projects",
        "saved_papers",
        "collections",
        "collection_papers",
        "research_notes",
        "reading_progress",
        "literature_reviews",
        "review_entries",
        "saved_comparisons",
        "subscriptions",
        "notifications",
        "sync_logs",
        "api_request_logs",
    }
    assert expected_tables.issubset(tables)
    assert cat_count == 155

    command.downgrade(cfg, "base")

    async def inspect_after_downgrade() -> tuple[set[str], list[tuple[object, ...]]]:
        engine = create_async_engine(disposable_pg_uri)
        try:
            async with engine.connect() as conn:
                remaining_tables = {
                    row[0]
                    for row in (
                        await conn.execute(
                            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                        )
                    ).fetchall()
                }
                remaining_enums = [
                    tuple(r)
                    for r in (
                        await conn.execute(
                            text(
                                "SELECT typname FROM pg_type WHERE typname IN "
                                "('user_role_enum','reading_status_enum',"
                                "'note_type_enum','alert_type_enum')"
                            )
                        )
                    ).fetchall()
                ]
                return remaining_tables, remaining_enums
        finally:
            await engine.dispose()

    remaining_tables, remaining_enums = asyncio.run(inspect_after_downgrade())
    assert remaining_tables == {"alembic_version"}
    assert remaining_enums == []

    command.upgrade(cfg, "head")


async def test_taxonomy_seed_idempotency(migrated_engine: AsyncEngine) -> None:
    """Verify seeding categories multiple times is idempotent and preserves official codes."""
    factory = create_session_factory(migrated_engine)
    async with session_scope(factory) as session:
        inserted = await seed_categories(session)
        assert inserted == 155

    async with session_scope(factory) as session:
        total = (await session.execute(select(func.count()).select_from(Category))).scalar_one()
        assert total == 155
        codes = {
            row[0]
            for row in (
                await session.execute(
                    select(Category.code).where(
                        Category.code.in_(["cs.AI", "cs.LG", "hep-th", "stat.ML", "econ.EM"])
                    )
                )
            ).fetchall()
        }
        assert codes == {"cs.AI", "cs.LG", "hep-th", "stat.ML", "econ.EM"}


async def test_modern_legacy_papers_versions_and_id_constraints(
    migrated_engine: AsyncEngine,
) -> None:
    """Verify modern/legacy IDs, invalid ID rejection, and paper version separation."""
    factory = create_session_factory(migrated_engine)
    now = datetime.now(UTC)

    async with session_scope(factory) as session:
        p_modern = Paper(
            arxiv_id="2303.08774",
            latest_version="v2",
            title="Test Modern Paper",
            abstract="Modern abstract on neural retrieval.",
            primary_category="cs.AI",
            published_at=now,
            updated_at=now,
            abs_url="https://arxiv.org/abs/2303.08774",
            pdf_url="https://arxiv.org/pdf/2303.08774",
        )
        p_legacy = Paper(
            arxiv_id="hep-th/9901001",
            latest_version="v3",
            title="Test Legacy Paper",
            abstract="Legacy abstract on string junctions.",
            primary_category="hep-th",
            published_at=now,
            updated_at=now,
            abs_url="https://arxiv.org/abs/hep-th/9901001",
            pdf_url="https://arxiv.org/pdf/hep-th/9901001",
        )
        session.add_all([p_modern, p_legacy])
        await session.flush()

        session.add_all(
            [
                PaperVersion(arxiv_id="2303.08774", version="v1", submitted_at=now),
                PaperVersion(arxiv_id="2303.08774", version="v2", submitted_at=now),
                PaperCategory(arxiv_id="2303.08774", category_code="cs.AI", is_primary=True),
            ]
        )

    # Versioned ID in canonical PK must fail CHECK constraint
    with pytest.raises(IntegrityError):
        async with session_scope(factory) as session:
            session.add(
                Paper(
                    arxiv_id="2303.08774v1",
                    title="Invalid Versioned ID",
                    abstract="Should fail.",
                    primary_category="cs.AI",
                    published_at=now,
                    updated_at=now,
                    abs_url="https://arxiv.org/abs/2303.08774v1",
                    pdf_url="https://arxiv.org/pdf/2303.08774v1",
                )
            )


async def test_author_ordering_and_homonym_preservation(migrated_engine: AsyncEngine) -> None:
    """Verify two distinct authors can share an identical name and positions are enforced."""
    factory = create_session_factory(migrated_engine)
    now = datetime.now(UTC)

    async with session_scope(factory) as session:
        session.add(
            Paper(
                arxiv_id="2401.00001",
                title="Homonym Author Ordering Paper",
                abstract="Testing identical author names.",
                primary_category="cs.LG",
                published_at=now,
                updated_at=now,
                abs_url="https://arxiv.org/abs/2401.00001",
                pdf_url="https://arxiv.org/pdf/2401.00001",
            )
        )
        a1 = Author(display_name="J. Wang", normalized_name="j. wang")
        a2 = Author(display_name="J. Wang", normalized_name="j. wang")
        session.add_all([a1, a2])
        await session.flush()

        session.add_all(
            [
                PaperAuthor(arxiv_id="2401.00001", author_id=a1.id, position=1),
                PaperAuthor(arxiv_id="2401.00001", author_id=a2.id, position=2),
            ]
        )

    # Duplicate position on same paper must fail
    with pytest.raises(IntegrityError):
        async with session_scope(factory) as session:
            a3 = Author(display_name="A. Researcher", normalized_name="a. researcher")
            session.add(a3)
            await session.flush()
            session.add(PaperAuthor(arxiv_id="2401.00001", author_id=a3.id, position=1))


async def test_fts_and_pgvector_similarity(migrated_engine: AsyncEngine) -> None:
    """Verify PostgreSQL TSVECTOR full-text search and pgvector HNSW cosine distance."""
    factory = create_session_factory(migrated_engine)
    now = datetime.now(UTC)

    vec_a = [1.0] + [0.0] * 383
    vec_b = [0.0, 1.0] + [0.0] * 382

    async with session_scope(factory) as session:
        session.add_all(
            [
                Paper(
                    arxiv_id="2402.00001",
                    title="Logistics Delay Prediction with Transformers",
                    abstract="Supply chain forecasting using attention architectures.",
                    primary_category="cs.LG",
                    published_at=now,
                    updated_at=now,
                    abs_url="https://arxiv.org/abs/2402.00001",
                    pdf_url="https://arxiv.org/pdf/2402.00001",
                ),
                Paper(
                    arxiv_id="2402.00002",
                    title="Quantum Entanglement in Optical Lattices",
                    abstract="Experimental quantum optics measurement.",
                    primary_category="quant-ph",
                    published_at=now,
                    updated_at=now,
                    abs_url="https://arxiv.org/abs/2402.00002",
                    pdf_url="https://arxiv.org/pdf/2402.00002",
                ),
            ]
        )
        await session.flush()
        session.add_all(
            [
                PaperKeyword(
                    arxiv_id="2402.00001",
                    keyword="supply chain",
                    score=0.91,
                    extraction_method="keybert",
                ),
                PaperEmbedding(arxiv_id="2402.00001", embedding=vec_a),
                PaperEmbedding(arxiv_id="2402.00002", embedding=vec_b),
            ]
        )

    async with session_scope(factory) as session:
        fts_hits = (
            (
                await session.execute(
                    select(Paper.arxiv_id).where(
                        Paper.search_vector.op("@@")(
                            func.websearch_to_tsquery("english", "logistics")
                        )
                    )
                )
            )
            .scalars()
            .all()
        )
        assert "2402.00001" in fts_hits
        assert "2402.00002" not in fts_hits

        nearest = (
            (
                await session.execute(
                    select(PaperEmbedding.arxiv_id).order_by(
                        PaperEmbedding.embedding.cosine_distance(vec_a)
                    )
                )
            )
            .scalars()
            .all()
        )
        assert nearest[0] == "2402.00001"


async def test_workspace_isolation_cascade_and_rollback(migrated_engine: AsyncEngine) -> None:
    """Verify user ownership cascade, unique constraints, and session_scope rollback."""
    factory = create_session_factory(migrated_engine)

    async with session_scope(factory) as session:
        u = User(
            email="student@example.edu",
            password_hash="argon2id$test_hash",
            full_name="Test Student",
        )
        session.add(u)
        await session.flush()
        user_id = u.id

        session.add(UserProfile(user_id=user_id, default_results_per_page=25))
        session.add(SavedPaper(user_id=user_id, arxiv_id="2402.00001", reading_status="to_read"))
        session.add(
            ReadingProgress(user_id=user_id, arxiv_id="2402.00001", last_page=3, progress_pct=30)
        )
        rev = LiteratureReview(user_id=user_id, title="Logistics Review")
        session.add(rev)
        await session.flush()
        session.add(
            ReviewEntry(review_id=rev.id, arxiv_id="2402.00001", objective="Forecast delays")
        )
        sub = Subscription(
            user_id=user_id, name="AI Feed", alert_type="category", query_value="cs.AI"
        )
        session.add(sub)
        await session.flush()
        session.add(
            Notification(
                user_id=user_id,
                subscription_id=sub.id,
                arxiv_id="2402.00001",
                title="New paper",
                message="Matched cs.AI",
            )
        )

    # Intentional exception inside session_scope must roll back cleanly
    with pytest.raises(RuntimeError):
        async with session_scope(factory) as session:
            session.add(
                User(
                    email="rolled_back@example.edu",
                    password_hash="hash",
                    full_name="Should Rollback",
                )
            )
            await session.flush()
            raise RuntimeError("Force rollback")

    async with session_scope(factory) as session:
        rb = (
            await session.execute(select(User).where(User.email == "rolled_back@example.edu"))
        ).scalar_one_or_none()
        assert rb is None

        # Deleting user cascades workspace records
        user_obj = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        await session.delete(user_obj)

    async with session_scope(factory) as session:
        saved_left = (
            (await session.execute(select(SavedPaper).where(SavedPaper.user_id == user_id)))
            .scalars()
            .all()
        )
        assert saved_left == []
