# arXiv Atom XML & Normalized Metadata Schema

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-03

---

## 1. XML Namespaces in Atom 1.0 Responses

Every `export.arxiv.org/api/query` response returns an Atom 1.0 XML `<feed>` declaring three namespaces:

| Prefix | Namespace URI | Purpose |
|---|---|---|
| *(default)* `atom` | `http://www.w3.org/2005/Atom` | Core Atom feed & entry fields (`id`, `title`, `summary`, `published`, `updated`, `author`, `link`, `category`) |
| `opensearch` | `http://a9.com/-/spec/opensearch/1.1/` | Pagination metadata (`totalResults`, `startIndex`, `itemsPerPage`) |
| `arxiv` | `http://arxiv.org/schemas/atom` | arXiv extensions (`primary_category`, `affiliation`, `comment`, `journal_ref`, `doi`) |

---

## 2. Feed-Level & Entry-Level Element Mapping

### 2.1 Feed Header Elements
* `<opensearch:totalResults>`: Integer total matching count (approximate/capped for pagination context).
* `<opensearch:startIndex>`: 0-based offset echoed from request `start`.
* `<opensearch:itemsPerPage>`: Echoed page size (`max_results`).

### 2.2 Entry (`<entry>`) Fields & Optionality

| XML Path | Required / Optional | Normalization Rule | Platform Target Field |
|---|---|---|---|
| `atom:id` | Required | Extract canonical base ID + version (e.g., `http://arxiv.org/abs/1706.03762v7` → `arxiv_id="1706.03762"`, `latest_version="v7"`) | `papers.arxiv_id`, `papers.latest_version` |
| `atom:title` | Required | Collapse internal newlines & multi-whitespace (Atom titles wrap lines) | `papers.title` |
| `atom:summary` | Required | Clean leading/trailing whitespace, preserve paragraph intent | `papers.abstract` |
| `atom:published` | Required | Parse ISO-8601 UTC timestamp (`v1` initial submission date) | `papers.published_at` |
| `atom:updated` | Required | Parse ISO-8601 UTC timestamp (latest version/metadata update) | `papers.updated_at` |
| `atom:author/atom:name` | Required ($\ge 1$) | Preserve exact author order (`position`) | `authors.name`, `paper_authors` |
| `atom:author/arxiv:affiliation` | **Optional** (0..N per author) | Store array of affiliations when present; `[]` when omitted (never infer) | `paper_authors.affiliation` |
| `arxiv:primary_category/@term` | Required | Extract primary arXiv category code | `papers.primary_category`, `paper_categories.is_primary=True` |
| `atom:category/@term` | Required ($\ge 1$) | Extract all listed categories (primary + cross-listings) | `paper_categories` |
| `arxiv:comment` | **Optional** | Store verbatim author comment (pages, figures, venue note); `NULL` if absent | `papers.comments` |
| `arxiv:journal_ref` | **Optional** | Store verbatim journal citation string; `NULL` if absent | `papers.journal_ref` |
| `arxiv:doi` & `atom:link[@title="doi"]` | **Optional** | Extract DOI string from `<arxiv:doi>` or `doi` link `href`; `NULL` if absent | `papers.doi` |
| `atom:link[@rel="alternate"]` | Required | Canonical abstract URL (`https://arxiv.org/abs/<id>`) | `papers.abs_url` |
| `atom:link[@title="pdf"]` | Required | Canonical PDF URL (`https://arxiv.org/pdf/<id>`) | `papers.pdf_url` |

---

## 3. Atom Error Responses & HTTP Errors

Per the official arXiv API User's Manual:
1. **Query-Syntax / Parameter Errors Returned as Atom XML:** When a malformed query or invalid parameter is passed, the API may still return `HTTP 200` (or `400`) containing a `<feed>` with a single `<entry>` whose `<id>` points to `http://arxiv.org/api/errors#...` and whose `<summary>` contains the human-readable error message.
   * **Parser Rule:** `parser.py` must check `<entry><id>` for the `http://arxiv.org/api/errors` prefix **before** normalizing entries and raise a typed `ArxivQueryError` rather than treating the error entry as a research paper!
2. **HTTP Status Errors:**
   * `HTTP 400 Bad Request`: Invalid request thresholds (e.g., `max_results > 30000` or malformed URL).
   * `HTTP 429 Too Many Requests` / `HTTP 503 Service Unavailable`: Rate limit exceeded or transient upstream overload → honor `Retry-After` and apply exponential backoff.
   * `HTTP 5xx`: Transient upstream error → trigger retry/circuit-breaker and cached fallback.

---

## 4. Security Rule for XML Ingestion
All Atom, OAI-PMH, and RSS XML payloads **must** be parsed with `defusedxml` (`defusedxml.ElementTree.fromstring`) so XML External Entity (XXE) injection and Billion Laughs entity expansion payloads are blocked at parse time.
