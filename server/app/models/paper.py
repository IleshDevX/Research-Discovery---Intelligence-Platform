"""Canonical arXiv papers, versions, authors, and official category taxonomy models."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin


class Paper(Base):
    """Canonical arXiv paper metadata (CC0 1.0 descriptive metadata only).

    Supports both modern IDs (e.g. '2303.08774', '0710.3491') and legacy IDs
    (e.g. 'hep-th/9901001', 'math.QA/0309123') without version suffixes.
    """

    __tablename__ = "papers"
    __table_args__ = (
        CheckConstraint(
            "arxiv_id ~ '^([a-z\\-]+(\\.[A-Z]{2})?/[0-9]{7}|[0-9]{4}\\.[0-9]{4,5})$'",
            name="valid_canonical_arxiv_id",
        ),
        Index("ix_papers_published_at_desc", "published_at"),
        Index("ix_papers_updated_at_desc", "updated_at"),
        Index("ix_papers_search_vector_gin", "search_vector", postgresql_using="gin"),
    )

    arxiv_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    latest_version: Mapped[str | None] = mapped_column(String(10), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str] = mapped_column(Text, nullable=False)
    primary_category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    doi: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    journal_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_no: Mapped[str | None] = mapped_column(String(120), nullable=True)
    license_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    abs_url: Mapped[str] = mapped_column(Text, nullable=False)
    pdf_url: Mapped[str] = mapped_column(Text, nullable=False)

    # PostgreSQL stored generated TSVECTOR for local full-text search
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(abstract, ''))",
            persisted=True,
        ),
        nullable=False,
    )

    # Provenance and metadata synchronization timestamps
    metadata_source: Mapped[str] = mapped_column(
        String(40), nullable=False, default="arxiv_query_api", server_default="arxiv_query_api"
    )
    oai_datestamp: Mapped[date | None] = mapped_column(Date, nullable=True)
    first_fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )

    versions: Mapped[list["PaperVersion"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan", order_by="PaperVersion.version"
    )
    author_links: Mapped[list["PaperAuthor"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan", order_by="PaperAuthor.position"
    )
    category_links: Mapped[list["PaperCategory"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )


class PaperVersion(UUIDPrimaryKeyMixin, Base):
    """Individual paper versions (v1..vN) harvested via OAI-PMH arXivRaw or versioned lookups."""

    __tablename__ = "paper_versions"
    __table_args__ = (UniqueConstraint("arxiv_id", "version", name="uq_paper_versions_id_ver"),)

    arxiv_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("papers.arxiv_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(10), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    size_str: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    provenance: Mapped[str] = mapped_column(
        String(40), nullable=False, default="oai_pmh_arxiv_raw", server_default="oai_pmh_arxiv_raw"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    paper: Mapped[Paper] = relationship(back_populates="versions")


class Author(UUIDPrimaryKeyMixin, Base):
    """Author record.

    NOTE: display_name and normalized_name are intentionally NOT unique because arXiv lacks
    persistent author identifiers (e.g. ORCID); identical names must never be assumed to
    represent the same physical person.
    """

    __tablename__ = "authors"

    display_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    paper_links: Mapped[list["PaperAuthor"]] = relationship(
        back_populates="author", cascade="all, delete-orphan"
    )


class PaperAuthor(UUIDPrimaryKeyMixin, Base):
    """Ordered paper-author link preserving submission order and optional affiliation."""

    __tablename__ = "paper_authors"
    __table_args__ = (
        UniqueConstraint("arxiv_id", "position", name="uq_paper_authors_position"),
        UniqueConstraint("arxiv_id", "author_id", name="uq_paper_authors_pair"),
        CheckConstraint("position >= 1", name="position_positive"),
        Index("ix_paper_authors_author_paper", "author_id", "arxiv_id"),
    )

    arxiv_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("papers.arxiv_id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("authors.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    affiliation: Mapped[str | None] = mapped_column(Text, nullable=True)

    paper: Mapped[Paper] = relationship(back_populates="author_links")
    author: Mapped[Author] = relationship(back_populates="paper_links")


class Category(Base):
    """Verified official arXiv subject category taxonomy."""

    __tablename__ = "categories"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    archive: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    group_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    paper_links: Mapped[list["PaperCategory"]] = relationship(back_populates="category")


class PaperCategory(Base):
    """Paper-to-category assignment distinguishing primary vs. cross-listed categories."""

    __tablename__ = "paper_categories"
    __table_args__ = (Index("ix_paper_categories_cat_primary", "category_code", "is_primary"),)

    arxiv_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("papers.arxiv_id", ondelete="CASCADE"), primary_key=True
    )
    category_code: Mapped[str] = mapped_column(
        String(32), ForeignKey("categories.code", ondelete="RESTRICT"), primary_key=True
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    paper: Mapped[Paper] = relationship(back_populates="category_links")
    category: Mapped[Category] = relationship(back_populates="paper_links")
