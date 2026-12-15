"""Secure defusedxml Atom 1.0, OpenSearch, and arXiv extension XML parser."""

from collections.abc import Sequence
from xml.etree.ElementTree import Element

import defusedxml.ElementTree as DefusedET
from defusedxml import DefusedXmlException

from app.integrations.arxiv.exceptions import ArxivMalformedResponseError, ArxivQueryError
from app.integrations.arxiv.normalizer import (
    extract_arxiv_ids,
    normalize_abstract,
    normalize_doi,
    normalize_link_url,
    normalize_optional_text,
    normalize_title,
    parse_iso_utc_datetime,
    reorder_entries_by_id_list,
)
from app.integrations.arxiv.schemas import (
    ArxivAuthorDTO,
    ArxivLinkDTO,
    ArxivPaginationDTO,
    ArxivPaperDTO,
    ArxivParsedFeedDTO,
)

ATOM_NS = "http://www.w3.org/2005/Atom"
OPENSEARCH_NS = "http://a9.com/-/spec/opensearch/1.1/"
ARXIV_NS = "http://arxiv.org/schemas/atom"

NS = {
    "atom": ATOM_NS,
    "os": OPENSEARCH_NS,
    "arxiv": ARXIV_NS,
}

ARXIV_ERROR_ID_PREFIX = "http://arxiv.org/api/errors"


def _parse_non_negative_int(raw_val: str | None, *, default: int, field_name: str) -> int:
    if raw_val is None or not raw_val.strip():
        return default
    try:
        parsed = int(raw_val.strip())
    except ValueError as exc:
        raise ArxivMalformedResponseError(
            f"Invalid integer value for OpenSearch field '{field_name}': '{raw_val}'"
        ) from exc
    if parsed < 0:
        raise ArxivMalformedResponseError(
            f"Negative value for OpenSearch field '{field_name}': {parsed}"
        )
    return parsed


def _parse_entry(entry: Element) -> ArxivPaperDTO:
    entry_id_raw = (entry.findtext("atom:id", default="", namespaces=NS)).strip()
    if entry_id_raw.startswith(ARXIV_ERROR_ID_PREFIX):
        summary = normalize_optional_text(entry.findtext("atom:summary", namespaces=NS))
        raise ArxivQueryError(
            message=summary or "arXiv Query API returned an unspecified query error.",
            error_uri=entry_id_raw,
        )

    if not entry_id_raw:
        raise ArxivMalformedResponseError("Atom <entry> is missing required <id> element.")

    canonical_id, versioned_id, version = extract_arxiv_ids(entry_id_raw)

    raw_title = entry.findtext("atom:title", namespaces=NS)
    if raw_title is None or not raw_title.strip():
        raise ArxivMalformedResponseError(
            f"Atom <entry> '{versioned_id}' is missing required <title>."
        )
    title = normalize_title(raw_title)

    raw_summary = entry.findtext("atom:summary", default="", namespaces=NS)
    abstract = normalize_abstract(raw_summary)

    published_raw = entry.findtext("atom:published", default="", namespaces=NS)
    updated_raw = entry.findtext("atom:updated", default="", namespaces=NS)
    published_at = parse_iso_utc_datetime(published_raw, field_name="published")
    updated_at = parse_iso_utc_datetime(updated_raw, field_name="updated")

    authors: list[ArxivAuthorDTO] = []
    for idx, author_el in enumerate(entry.findall("atom:author", namespaces=NS), start=1):
        author_name = normalize_optional_text(author_el.findtext("atom:name", namespaces=NS))
        if not author_name:
            continue
        affiliations: list[str] = []
        for aff_el in author_el.findall("arxiv:affiliation", namespaces=NS):
            aff_text = normalize_optional_text(aff_el.text)
            if aff_text:
                affiliations.append(aff_text)
        authors.append(ArxivAuthorDTO(name=author_name, position=idx, affiliations=affiliations))

    primary_cat_el = entry.find("arxiv:primary_category", namespaces=NS)
    primary_category: str | None = None
    if primary_cat_el is not None:
        primary_category = normalize_optional_text(primary_cat_el.attrib.get("term"))

    categories: list[str] = []
    seen_cats: set[str] = set()
    for cat_el in entry.findall("atom:category", namespaces=NS):
        term = normalize_optional_text(cat_el.attrib.get("term"))
        if term and term not in seen_cats:
            categories.append(term)
            seen_cats.add(term)

    if primary_category is None and categories:
        primary_category = categories[0]

    links: list[ArxivLinkDTO] = []
    abs_url: str | None = None
    pdf_url: str | None = None
    doi_from_link: str | None = None

    for link_el in entry.findall("atom:link", namespaces=NS):
        href = normalize_optional_text(link_el.attrib.get("href"))
        if not href:
            continue
        rel = normalize_optional_text(link_el.attrib.get("rel"))
        link_type = normalize_optional_text(link_el.attrib.get("type"))
        link_title = normalize_optional_text(link_el.attrib.get("title"))

        normalized_href = normalize_link_url(href)
        links.append(ArxivLinkDTO(href=normalized_href, rel=rel, type=link_type, title=link_title))

        if rel == "alternate" and abs_url is None:
            abs_url = normalized_href
        elif link_title == "pdf" and pdf_url is None:
            pdf_url = normalized_href
        elif link_title == "doi" and doi_from_link is None:
            doi_from_link = normalized_href

    doi_element_text = entry.findtext("arxiv:doi", namespaces=NS)
    doi = normalize_doi(doi_element_text) or normalize_doi(doi_from_link)
    journal_ref = normalize_optional_text(entry.findtext("arxiv:journal_ref", namespaces=NS))
    comments = normalize_optional_text(entry.findtext("arxiv:comment", namespaces=NS))

    return ArxivPaperDTO(
        arxiv_id=canonical_id,
        versioned_id=versioned_id,
        version=version,
        title=title,
        abstract=abstract,
        authors=authors,
        primary_category=primary_category,
        categories=categories,
        published_at=published_at,
        updated_at=updated_at,
        doi=doi,
        journal_ref=journal_ref,
        comments=comments,
        abs_url=abs_url,
        pdf_url=pdf_url,
        links=links,
    )


def parse_arxiv_atom_feed(
    raw_xml: bytes,
    *,
    requested_ids: Sequence[str] | None = None,
) -> ArxivParsedFeedDTO:
    """Safely parse and normalize an arXiv Atom 1.0 XML feed into validated Pydantic DTOs."""
    if not raw_xml or not raw_xml.strip():
        raise ArxivMalformedResponseError("Received empty XML payload from arXiv.")

    try:
        root = DefusedET.fromstring(raw_xml)
    except (DefusedXmlException, Exception) as exc:
        raise ArxivMalformedResponseError(
            f"Invalid or unsafe XML received from arXiv: {type(exc).__name__}"
        ) from exc

    expected_feed_tag = f"{{{ATOM_NS}}}feed"
    if root.tag != expected_feed_tag:
        raise ArxivMalformedResponseError(
            f"Unexpected XML root element '{root.tag}'; expected Atom <feed>."
        )

    entry_elements = root.findall("atom:entry", namespaces=NS)
    parsed_entries = [_parse_entry(el) for el in entry_elements]
    ordered_entries = reorder_entries_by_id_list(parsed_entries, requested_ids)

    total_results = _parse_non_negative_int(
        root.findtext("os:totalResults", namespaces=NS),
        default=len(ordered_entries),
        field_name="opensearch:totalResults",
    )
    start_index = _parse_non_negative_int(
        root.findtext("os:startIndex", namespaces=NS),
        default=0,
        field_name="opensearch:startIndex",
    )
    items_per_page = _parse_non_negative_int(
        root.findtext("os:itemsPerPage", namespaces=NS),
        default=len(ordered_entries),
        field_name="opensearch:itemsPerPage",
    )

    feed_id = normalize_optional_text(root.findtext("atom:id", namespaces=NS))
    feed_title = normalize_optional_text(root.findtext("atom:title", namespaces=NS))
    feed_updated_raw = root.findtext("atom:updated", namespaces=NS)
    feed_updated = (
        parse_iso_utc_datetime(feed_updated_raw, field_name="feed.updated")
        if feed_updated_raw and feed_updated_raw.strip()
        else None
    )

    return ArxivParsedFeedDTO(
        feed_id=feed_id,
        feed_title=feed_title,
        feed_updated=feed_updated,
        pagination=ArxivPaginationDTO(
            total_results=total_results,
            start_index=start_index,
            items_per_page=items_per_page,
        ),
        entries=ordered_entries,
        is_empty=len(ordered_entries) == 0,
    )
