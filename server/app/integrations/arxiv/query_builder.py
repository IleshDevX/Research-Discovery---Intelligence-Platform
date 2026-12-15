"""Reusable AST-driven arXiv Query API compiler and URL preview generator."""

import re
from datetime import UTC, date, datetime
from urllib.parse import urlencode

from pydantic import ValidationError

from app.integrations.arxiv.exceptions import ArxivValidationError
from app.integrations.arxiv.schemas import (
    APPROVED_ARXIV_QUERY_ENDPOINT,
    ArxivQueryParams,
    ArxivSearchField,
    ArxivStructuredQueryRequest,
    QueryGroupNode,
    QueryNode,
    QueryTermNode,
)

# Strip control characters and double quotes inside user tokens so phrase quoting cannot break
_UNSAFE_TOKEN_CHARS_RE = re.compile(r'[\x00-\x1f\x7f"]+')


def _sanitize_term_text(raw: str) -> str:
    cleaned = _UNSAFE_TOKEN_CHARS_RE.sub(" ", raw)
    return " ".join(cleaned.split())


def compile_term_node(node: QueryTermNode) -> str:
    """Compile a single field term or exact phrase into valid arXiv query syntax."""
    cleaned = _sanitize_term_text(node.value)
    if not cleaned:
        raise ArxivValidationError(
            f"Search term for field '{node.field}' is empty after sanitizing."
        )

    if node.field in ("cat", "id"):
        return f"{node.field}:{cleaned}"

    if node.exact_phrase:
        return f'{node.field}:"{cleaned}"'

    tokens = cleaned.split(" ")
    if len(tokens) == 1:
        return f"{node.field}:{tokens[0]}"

    # arXiv binds field prefixes per token unless grouped or quoted
    joined = " AND ".join(f"{node.field}:{tok}" for tok in tokens)
    return f"({joined})"


def compile_query_node(node: QueryNode, *, is_root: bool = False) -> str:
    """Recursively compile a QueryNode AST with explicit parentheses for precedence."""
    if isinstance(node, QueryTermNode):
        return compile_term_node(node)

    assert isinstance(node, QueryGroupNode)
    compiled_children = [compile_query_node(child, is_root=False) for child in node.children]
    expr = f" {node.operator} ".join(compiled_children)
    return expr if is_root else f"({expr})"


def format_submitted_date_range(
    date_from: datetime | date | None,
    date_to: datetime | date | None,
) -> str | None:
    """Format UTC submittedDate:[YYYYMMDDHHMM TO YYYYMMDDHHMM] arXiv range expression."""
    if date_from is None and date_to is None:
        return None

    def _to_utc_str(val: datetime | date | None, default_str: str, *, is_end: bool) -> str:
        if val is None:
            return default_str
        if isinstance(val, datetime):
            dt = val.replace(tzinfo=UTC) if val.tzinfo is None else val.astimezone(UTC)
        else:
            dt = (
                datetime(val.year, val.month, val.day, 23, 59, tzinfo=UTC)
                if is_end
                else datetime(val.year, val.month, val.day, 0, 0, tzinfo=UTC)
            )
        return dt.strftime("%Y%m%d%H%M")

    start_str = _to_utc_str(date_from, "199108010000", is_end=False)
    end_str = _to_utc_str(date_to, datetime.now(UTC).strftime("%Y%m%d%H%M"), is_end=True)
    return f"submittedDate:[{start_str} TO {end_str}]"


def _field_clause(field: ArxivSearchField, value: str, *, exact_phrase: bool) -> QueryTermNode:
    return QueryTermNode(field=field, value=value, exact_phrase=exact_phrase)


def build_arxiv_query(request: ArxivStructuredQueryRequest) -> tuple[ArxivQueryParams, str]:
    """Compile a structured query request into validated ArxivQueryParams and encoded URL."""
    positive_clauses: list[str] = []

    if request.query_tree is not None:
        compiled_tree = compile_query_node(request.query_tree, is_root=False)
        positive_clauses.append(compiled_tree)

    field_inputs: list[tuple[ArxivSearchField, str | None]] = [
        ("all", request.keywords),
        ("ti", request.title),
        ("au", request.author),
        ("abs", request.abstract),
        ("co", request.comments),
        ("jr", request.journal_ref),
        ("rn", request.report_number),
    ]
    for field_name, val in field_inputs:
        if val is not None:
            positive_clauses.append(
                compile_term_node(_field_clause(field_name, val, exact_phrase=request.exact_phrase))
            )

    if request.categories:
        if len(request.categories) == 1:
            positive_clauses.append(f"cat:{request.categories[0]}")
        else:
            cat_expr = " OR ".join(f"cat:{c}" for c in request.categories)
            positive_clauses.append(f"({cat_expr})")

    date_clause = format_submitted_date_range(
        request.submitted_date_from,
        request.submitted_date_to,
    )
    if date_clause is not None:
        positive_clauses.append(date_clause)

    search_query: str | None = None
    if positive_clauses:
        search_query = " AND ".join(positive_clauses)

    if request.exclude_terms:
        if search_query is None:
            raise ArxivValidationError(
                "exclude_terms requires at least one positive search condition."
            )
        excl_clauses = [
            compile_term_node(
                QueryTermNode(field="all", value=term, exact_phrase=request.exact_phrase)
            )
            for term in request.exclude_terms
        ]
        search_query = f"{search_query} ANDNOT " + " ANDNOT ".join(excl_clauses)

    try:
        params = ArxivQueryParams(
            search_query=search_query,
            id_list=request.id_list,
            start=request.start,
            max_results=request.max_results,
            sort_by=request.sort_by,
            sort_order=request.sort_order,
        )
    except ValidationError as exc:
        raise ArxivValidationError(
            "Failed to compile valid arXiv query parameters.",
            details={"errors": exc.errors()},
        ) from exc

    encoded_url = f"{APPROVED_ARXIV_QUERY_ENDPOINT}?{urlencode(params.to_http_params())}"
    return params, encoded_url
