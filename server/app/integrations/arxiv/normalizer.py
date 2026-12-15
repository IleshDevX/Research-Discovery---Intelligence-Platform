"""Deterministic metadata normalization helpers for arXiv Atom responses."""

import re
from collections.abc import Sequence
from datetime import UTC, datetime

from app.integrations.arxiv.exceptions import ArxivMalformedResponseError
from app.integrations.arxiv.schemas import ArxivPaperDTO, split_arxiv_identifier

_ABS_URL_PREFIX_RE = re.compile(r"^https?://(?:export\.)?arxiv\.org/abs/")
_DOI_URL_PREFIX_RE = re.compile(r"^https?://(?:dx\.)?doi\.org/", re.IGNORECASE)
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n+")


def normalize_title(raw_title: str) -> str:
    """Collapse Atom line-wrapping whitespace in titles while preserving Unicode & LaTeX."""
    return " ".join(raw_title.split())


def normalize_abstract(raw_summary: str) -> str:
    """Normalize Atom line-wrapping in abstracts while preserving paragraphs, Unicode, and math."""
    normalized_newlines = raw_summary.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized_newlines:
        return ""
    paragraphs = _PARAGRAPH_SPLIT_RE.split(normalized_newlines)
    cleaned_paragraphs: list[str] = []
    for para in paragraphs:
        single_line = " ".join(para.split())
        if single_line:
            cleaned_paragraphs.append(single_line)
    return "\n\n".join(cleaned_paragraphs)


def normalize_optional_text(raw_text: str | None) -> str | None:
    """Normalize optional metadata strings; return None when absent or blank."""
    if raw_text is None:
        return None
    cleaned = " ".join(raw_text.split())
    return cleaned if cleaned else None


def normalize_doi(raw_doi: str | None) -> str | None:
    """Normalize optional DOI string without fabricating missing values."""
    cleaned = normalize_optional_text(raw_doi)
    if cleaned is None:
        return None
    cleaned = _DOI_URL_PREFIX_RE.sub("", cleaned).strip()
    return cleaned if cleaned else None


def extract_arxiv_ids(raw_entry_id: str) -> tuple[str, str, str | None]:
    """Extract (canonical_id, versioned_id, version) from an Atom entry <id>."""
    cleaned = raw_entry_id.strip()
    stripped = _ABS_URL_PREFIX_RE.sub("", cleaned)
    try:
        canonical_id, version = split_arxiv_identifier(stripped)
    except ValueError as exc:
        raise ArxivMalformedResponseError(
            f"Entry <id> does not contain a valid arXiv identifier: '{raw_entry_id}'"
        ) from exc
    return canonical_id, stripped, version


def parse_iso_utc_datetime(raw_dt: str, *, field_name: str) -> datetime:
    """Parse an ISO-8601 Atom timestamp into a timezone-aware UTC datetime."""
    cleaned = raw_dt.strip()
    if not cleaned:
        raise ArxivMalformedResponseError(f"Missing required timestamp field '{field_name}'.")
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise ArxivMalformedResponseError(
            f"Invalid ISO-8601 timestamp for '{field_name}': '{raw_dt}'"
        ) from exc
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def normalize_link_url(href: str) -> str:
    """Upgrade canonical http://arxiv.org links to https:// without modifying external links."""
    cleaned = href.strip()
    if cleaned.startswith("http://arxiv.org/"):
        return f"https://{cleaned[len('http://') :]}"
    return cleaned


def reorder_entries_by_id_list(
    entries: list[ArxivPaperDTO],
    requested_ids: Sequence[str] | None,
) -> list[ArxivPaperDTO]:
    """Deterministically order parsed entries to match id_list caller order (DEC-010)."""
    if not requested_ids or not entries:
        return entries

    by_versioned = {entry.versioned_id: entry for entry in entries}
    by_canonical = {entry.arxiv_id: entry for entry in entries}
    ordered: list[ArxivPaperDTO] = []
    seen_ids: set[str] = set()

    for req_id in requested_ids:
        canonical, _ver = split_arxiv_identifier(req_id)
        match = by_versioned.get(req_id) or by_canonical.get(canonical)
        if match is not None and match.versioned_id not in seen_ids:
            ordered.append(match)
            seen_ids.add(match.versioned_id)

    for entry in entries:
        if entry.versioned_id not in seen_ids:
            ordered.append(entry)
            seen_ids.add(entry.versioned_id)

    return ordered
