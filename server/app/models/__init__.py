"""Model registry exporting Base and all ORM models for Alembic metadata discovery."""

from app.models.base import Base
from app.models.intelligence import PaperEmbedding, PaperKeyword
from app.models.monitoring import ApiRequestLog, Notification, Subscription, SyncLog
from app.models.paper import (
    Author,
    Category,
    Paper,
    PaperAuthor,
    PaperCategory,
    PaperVersion,
)
from app.models.user import RefreshToken, User, UserProfile
from app.models.workspace import (
    Collection,
    CollectionPaper,
    LiteratureReview,
    ReadingProgress,
    ResearchNote,
    ResearchProject,
    ReviewEntry,
    SavedComparison,
    SavedPaper,
    SearchHistory,
)

__all__ = [
    "ApiRequestLog",
    "Author",
    "Base",
    "Category",
    "Collection",
    "CollectionPaper",
    "LiteratureReview",
    "Notification",
    "Paper",
    "PaperAuthor",
    "PaperCategory",
    "PaperEmbedding",
    "PaperKeyword",
    "PaperVersion",
    "ReadingProgress",
    "RefreshToken",
    "ResearchNote",
    "ResearchProject",
    "ReviewEntry",
    "SavedComparison",
    "SavedPaper",
    "SearchHistory",
    "Subscription",
    "SyncLog",
    "User",
    "UserProfile",
]
