"""User-owned research workspace models with strict user_id isolation."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

reading_status_enum = Enum(
    "to_read",
    "currently_reading",
    "completed",
    "important",
    "under_review",
    name="reading_status_enum",
)

note_type_enum = Enum("note", "highlight", "bookmark", name="note_type_enum")


class SearchHistory(UUIDPrimaryKeyMixin, Base):
    """Per-user executed search audit for quick re-run."""

    __tablename__ = "search_history"
    __table_args__ = (Index("ix_search_history_user_executed", "user_id", "executed_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    compiled_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    filters_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    search_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default="keyword", server_default="keyword"
    )
    result_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ResearchProject(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level student/researcher project grouping collections, comparisons, and reviews."""

    __tablename__ = "research_projects"
    __table_args__ = (UniqueConstraint("user_id", "title", name="uq_research_projects_user_title"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class SavedPaper(UUIDPrimaryKeyMixin, Base):
    """User's saved/bookmarked paper entry with reading status and tags."""

    __tablename__ = "saved_papers"
    __table_args__ = (
        UniqueConstraint("user_id", "arxiv_id", name="uq_saved_papers_user_paper"),
        Index("ix_saved_papers_user_status", "user_id", "reading_status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    arxiv_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("papers.arxiv_id", ondelete="RESTRICT"), nullable=False
    )
    is_favorite: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    reading_status: Mapped[str] = mapped_column(
        reading_status_enum, nullable=False, default="to_read", server_default="to_read"
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list, server_default="{}"
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Collection(UUIDPrimaryKeyMixin, Base):
    """Hierarchical research folder/collection owned by a user."""

    __tablename__ = "collections"
    __table_args__ = (
        UniqueConstraint("user_id", "parent_id", "name", name="uq_collections_user_parent_name"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("collections.id", ondelete="CASCADE"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    color_hex: Mapped[str] = mapped_column(
        String(7), nullable=False, default="#1D4ED8", server_default="#1D4ED8"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CollectionPaper(Base):
    """Many-to-many join between collections and saved_papers."""

    __tablename__ = "collection_papers"

    collection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True
    )
    saved_paper_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("saved_papers.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ResearchNote(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Personal notes, PDF coordinate highlights, and page bookmarks."""

    __tablename__ = "research_notes"
    __table_args__ = (Index("ix_research_notes_user_paper", "user_id", "arxiv_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    arxiv_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("papers.arxiv_id", ondelete="CASCADE"), nullable=False
    )
    note_type: Mapped[str] = mapped_column(
        note_type_enum, nullable=False, default="note", server_default="note"
    )
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_label: Mapped[str | None] = mapped_column(String(150), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    quote_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    rects_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    color: Mapped[str] = mapped_column(
        String(24), nullable=False, default="yellow", server_default="yellow"
    )


class ReadingProgress(UUIDPrimaryKeyMixin, Base):
    """Per-user reading progress and last opened page inside the Reading Workspace."""

    __tablename__ = "reading_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "arxiv_id", name="uq_reading_progress_user_paper"),
        CheckConstraint("last_page >= 1", name="last_page_positive"),
        CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="progress_pct_range"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    arxiv_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("papers.arxiv_id", ondelete="CASCADE"), nullable=False
    )
    last_page: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    total_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    progress_pct: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    last_opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class LiteratureReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured Literature Review Workspace owned by a user."""

    __tablename__ = "literature_reviews"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    problem_statement: Mapped[str | None] = mapped_column(Text, nullable=True)
    research_questions: Mapped[str | None] = mapped_column(Text, nullable=True)
    synthesis_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ReviewEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Single paper row inside a Literature Review Matrix."""

    __tablename__ = "review_entries"
    __table_args__ = (
        UniqueConstraint("review_id", "arxiv_id", name="uq_review_entries_rev_paper"),
    )

    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("literature_reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    arxiv_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("papers.arxiv_id", ondelete="RESTRICT"), nullable=False
    )
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)
    methodology: Mapped[str | None] = mapped_column(Text, nullable=True)
    datasets: Mapped[str | None] = mapped_column(Text, nullable=True)
    algorithms: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation_metrics: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_findings: Mapped[str | None] = mapped_column(Text, nullable=True)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    research_gaps: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(
        String(40), nullable=False, default="user_entered", server_default="user_entered"
    )


class SavedComparison(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted multi-paper side-by-side comparison snapshot."""

    __tablename__ = "saved_comparisons"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    arxiv_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    matrix_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
