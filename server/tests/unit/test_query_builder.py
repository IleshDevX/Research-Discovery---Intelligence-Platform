"""Unit tests for the AST query builder, operators, date ranges, and edge cases."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from app.integrations.arxiv import (
    ArxivStructuredQueryRequest,
    ArxivValidationError,
    QueryGroupNode,
    QueryTermNode,
    build_arxiv_query,
)
from pydantic import ValidationError


def test_build_query_supports_all_fields_dates_sorting_and_pagination() -> None:
    tz_plus_5 = timezone(timedelta(hours=5))
    req = ArxivStructuredQueryRequest(
        keywords="graph learning",
        title="attention",
        author="Yoshua Bengio",
        abstract="protein folding",
        comments="NeurIPS",
        journal_ref="Nature",
        report_number="TR-2025",
        categories=["cs.LG", "stat.ML"],
        exclude_terms=["survey"],
        submitted_date_from=datetime(2024, 1, 1, 5, 0, tzinfo=tz_plus_5),  # 00:00 UTC
        submitted_date_to=date(2024, 12, 31),
        start=25,
        max_results=50,
        sort_by="submittedDate",
        sort_order="ascending",
    )
    params, url = build_arxiv_query(req)

    assert params.start == 25
    assert params.max_results == 50
    assert params.sort_by == "submittedDate"
    assert params.sort_order == "ascending"
    assert params.search_query is not None
    assert "(all:graph AND all:learning)" in params.search_query
    assert "ti:attention" in params.search_query
    assert "(au:Yoshua AND au:Bengio)" in params.search_query
    assert "(abs:protein AND abs:folding)" in params.search_query
    assert "co:NeurIPS" in params.search_query
    assert "jr:Nature" in params.search_query
    assert "rn:TR-2025" in params.search_query
    assert "(cat:cs.LG OR cat:stat.ML)" in params.search_query
    assert "submittedDate:[202401010000 TO 202412312359]" in params.search_query
    assert "ANDNOT all:survey" in params.search_query
    assert url.startswith("https://export.arxiv.org/api/query?")
    assert "%28" in url and "%29" in url


def test_nested_boolean_precedence_and_exact_phrases() -> None:
    tree = QueryGroupNode(
        operator="AND",
        children=[
            QueryGroupNode(
                operator="OR",
                children=[
                    QueryTermNode(field="all", value="machine learning", exact_phrase=True),
                    QueryTermNode(field="all", value="deep learning", exact_phrase=True),
                ],
            ),
            QueryGroupNode(
                operator="ANDNOT",
                children=[
                    QueryTermNode(field="ti", value="logistics delay", exact_phrase=True),
                    QueryTermNode(field="cat", value="q-fin.TR"),
                ],
            ),
        ],
    )
    req = ArxivStructuredQueryRequest(query_tree=tree)
    params, _url = build_arxiv_query(req)
    assert params.search_query == (
        '((all:"machine learning" OR all:"deep learning") '
        'AND (ti:"logistics delay" ANDNOT cat:q-fin.TR))'
    )


def test_special_characters_unicode_and_quote_sanitization() -> None:
    req = ArxivStructuredQueryRequest(
        title='C++ "Schrödinger" self-supervised',
        exact_phrase=True,
    )
    params, _url = build_arxiv_query(req)
    assert params.search_query == 'ti:"C++ Schrödinger self-supervised"'

    req_id_list = ArxivStructuredQueryRequest(
        id_list=["1706.03762v5", "hep-th/9901001"],
        keywords="transformers",
    )
    params2, url2 = build_arxiv_query(req_id_list)
    assert params2.id_list == ["1706.03762v5", "hep-th/9901001"]
    assert params2.search_query == "all:transformers"
    assert "id_list=1706.03762v5%2Chep-th%2F9901001" in url2


def test_invalid_dates_fields_and_empty_conditions_raise_errors() -> None:
    # Inverted date range
    with pytest.raises(ValidationError, match="submitted_date_from"):
        ArxivStructuredQueryRequest(
            keywords="ai",
            submitted_date_from=datetime(2025, 5, 1, tzinfo=UTC),
            submitted_date_to=datetime(2024, 5, 1, tzinfo=UTC),
        )

    # Pre-arXiv founding date
    with pytest.raises(ValidationError, match="1991-08-01"):
        ArxivStructuredQueryRequest(
            keywords="ai",
            submitted_date_from=date(1989, 1, 1),
        )

    # Unsupported field prefix (e.g. lastUpdatedDate is sort-only, not searchable)
    with pytest.raises(ValidationError):
        QueryTermNode(field="lastUpdatedDate", value="2024")  # type: ignore[arg-type]

    # Exclude terms alone without positive condition
    with pytest.raises(ArxivValidationError):
        build_arxiv_query(
            ArxivStructuredQueryRequest(id_list=["1706.03762"], exclude_terms=["bad"])
        )

    # Empty term after sanitizing quotes/control chars
    with pytest.raises(ArxivValidationError):
        build_arxiv_query(ArxivStructuredQueryRequest(keywords='""\n\t'))
