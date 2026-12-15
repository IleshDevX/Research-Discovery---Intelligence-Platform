"""Unit tests for secure Atom XML parsing, normalization, and error distinction."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.integrations.arxiv import (
    ArxivMalformedResponseError,
    ArxivQueryError,
    parse_arxiv_atom_feed,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "arxiv"


def load_fixture(name: str) -> bytes:
    return (FIXTURES_DIR / name).read_bytes()


def test_parse_id_list_preserves_legacy_ids_and_caller_order() -> None:
    xml_bytes = load_fixture("id_list_modern_and_legacy.xml")
    # Fixture lists hep-th/9901001v3 first and 1706.03762v5 second; request opposite order
    parsed = parse_arxiv_atom_feed(xml_bytes, requested_ids=["1706.03762v5", "hep-th/9901001"])

    assert parsed.is_empty is False
    assert parsed.pagination.total_results == 2
    assert parsed.pagination.start_index == 0
    assert parsed.pagination.items_per_page == 10
    assert len(parsed.entries) == 2

    first = parsed.entries[0]
    assert first.arxiv_id == "1706.03762"
    assert first.versioned_id == "1706.03762v5"
    assert first.version == "v5"
    assert first.doi is None
    assert first.journal_ref is None
    assert first.comments is None
    assert first.authors[0].affiliations == []
    assert first.abs_url == "https://arxiv.org/abs/1706.03762v5"
    assert first.pdf_url == "https://arxiv.org/pdf/1706.03762v5"

    second = parsed.entries[1]
    assert second.arxiv_id == "hep-th/9901001"
    assert second.versioned_id == "hep-th/9901001v3"
    assert second.version == "v3"
    assert second.doi == "10.1143/PTP.101.1155"
    assert second.journal_ref == "Prog.Theor.Phys.101:1155-1164,1999"


def test_parse_unicode_math_whitespace_affiliations_and_missing_fields() -> None:
    xml_bytes = load_fixture("unicode_math_affiliations.xml")
    parsed = parse_arxiv_atom_feed(xml_bytes)

    assert len(parsed.entries) == 2
    e1 = parsed.entries[0]
    assert e1.title == "Schrödinger Operators on $\\mathcal{O}(n^2)$ Graphs"
    assert e1.abstract == (
        "We analyze α-decay bounds where $\\sum_{i=1}^n \\alpha_i \\le 1$ "
        "holds across sparse manifolds.\n\n"
        "Second paragraph preserves $E = mc^2$ and → arrows cleanly."
    )
    assert e1.authors[0].name == "Élodie Müller"
    assert e1.authors[0].position == 1
    assert e1.authors[0].affiliations == ["ETH Zürich"]
    assert e1.authors[1].name == "Kenji Sato"
    assert e1.authors[1].position == 2
    assert e1.authors[1].affiliations == ["University of Tokyo", "RIKEN AIP"]
    assert e1.comments == "18 pages, 4 figures; accepted at NeurIPS"
    assert e1.doi == "10.1007/s00220-024-0001"
    assert e1.primary_category == "math-ph"
    assert e1.categories == ["math-ph", "cs.LG"]
    assert e1.published_at == datetime(2024, 5, 20, 9, 15, tzinfo=UTC)

    e2 = parsed.entries[1]
    assert e2.arxiv_id == "2405.99999"
    assert e2.version is None
    assert e2.doi is None
    assert e2.journal_ref is None
    assert e2.comments is None
    assert e2.pdf_url is None
    assert e2.provenance == "arxiv_native_metadata"


def test_parse_distinguishes_empty_results_from_api_errors() -> None:
    empty_xml = load_fixture("empty_search_results.xml")
    parsed = parse_arxiv_atom_feed(empty_xml)
    assert parsed.is_empty is True
    assert parsed.entries == []
    assert parsed.pagination.total_results == 0
    assert parsed.pagination.items_per_page == 10

    error_xml = load_fixture("atom_error_entry.xml")
    with pytest.raises(ArxivQueryError, match="incorrect id format"):
        parse_arxiv_atom_feed(error_xml)


def test_parse_rejects_xxe_malformed_and_invalid_structures() -> None:
    for bad_fixture in ("xxe_attack.xml", "malformed.xml"):
        with pytest.raises(ArxivMalformedResponseError):
            parse_arxiv_atom_feed(load_fixture(bad_fixture))

    with pytest.raises(ArxivMalformedResponseError):
        parse_arxiv_atom_feed(b"")

    with pytest.raises(ArxivMalformedResponseError):
        parse_arxiv_atom_feed(b"<rss><channel></channel></rss>")

    bad_opensearch = (
        b'<feed xmlns="http://www.w3.org/2005/Atom" '
        b'xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">'
        b"<opensearch:totalResults>not-an-int</opensearch:totalResults>"
        b"</feed>"
    )
    with pytest.raises(ArxivMalformedResponseError, match="opensearch:totalResults"):
        parse_arxiv_atom_feed(bad_opensearch)

    missing_title = (
        b'<feed xmlns="http://www.w3.org/2005/Atom">'
        b"<entry><id>http://arxiv.org/abs/2401.00001</id>"
        b"<published>2024-01-01T00:00:00Z</published>"
        b"<updated>2024-01-01T00:00:00Z</updated>"
        b"</entry></feed>"
    )
    with pytest.raises(ArxivMalformedResponseError, match="missing required <title>"):
        parse_arxiv_atom_feed(missing_title)
