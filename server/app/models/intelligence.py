"""Application-derived NLP intelligence models (keywords and pgvector embeddings)."""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Float, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PaperKeyword(UUIDPrimaryKeyMixin, Base):
    """Application-extracted paper keywords (TF-IDF or KeyBERT)."""

    __tablename__ = "paper_keywords"
    __table_args__ = (
        UniqueConstraint(
            "arxiv_id",
            "keyword",
            "extraction_method",
            name="uq_paper_keywords_paper_kw_method",
        ),
    )

    arxiv_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("papers.arxiv_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), nullable=False)
    provenance: Mapped[str] = mapped_column(
        String(40), nullable=False, default="application_nlp", server_default="application_nlp"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PaperEmbedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Dense semantic vectors (384-dim all-MiniLM-L6-v2) indexed via pgvector HNSW."""

    __tablename__ = "paper_embeddings"
    __table_args__ = (
        UniqueConstraint("arxiv_id", "model_name", name="uq_paper_embeddings_paper_model"),
        Index(
            "ix_paper_embeddings_hnsw_cosine",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    arxiv_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("papers.arxiv_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        default="sentence-transformers/all-MiniLM-L6-v2",
        server_default="sentence-transformers/all-MiniLM-L6-v2",
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(384), nullable=False)
    source_scope: Mapped[str] = mapped_column(
        String(40), nullable=False, default="title_abstract", server_default="title_abstract"
    )
