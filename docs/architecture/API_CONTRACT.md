# Backend REST API Contract (`/api/v1`)

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-04  
> **Serialization:** JSON (UTF-8), ISO-8601 UTC timestamps, Pydantic v2 strict validation

---

## 1. Unified Response & Error Contract

### 1.1 Standard Error Envelope
Every `4xx` / `5xx` error returns a deterministic JSON envelope (never raw stack traces or secrets):

```json
{
  "error": {
    "code": "ARXIV_UPSTREAM_TIMEOUT",
    "message": "arXiv Query API did not respond in time. Showing cached fallback if available.",
    "details": {
      "retry_after_seconds": 6,
      "upstream": "export.arxiv.org"
    },
    "request_id": "req_9f2a81c4"
  }
}
```

| HTTP Status | Standard `error.code` Examples | Trigger |
|---|---|---|
| `400` / `422` | `VALIDATION_ERROR`, `ARXIV_INVALID_QUERY`, `UNSUPPORTED_PREFIX` | Invalid Pydantic payload, `lastUpdatedDate:` in `search_query`, `start + max_results > 30000` |
| `401` / `403` | `AUTH_REQUIRED`, `TOKEN_EXPIRED`, `FORBIDDEN_RESOURCE`, `ADMIN_REQUIRED` | Missing/expired JWT, cross-user access attempt, non-admin hitting `/admin/*` |
| `404` | `PAPER_NOT_FOUND`, `COLLECTION_NOT_FOUND`, `REVIEW_NOT_FOUND` | Unknown `arxiv_id` or resource UUID |
| `429` | `CLIENT_RATE_LIMITED` | Client exceeds backend IP/user rate limit |
| `503` | `ARXIV_CIRCUIT_OPEN`, `ARXIV_THROTTLE_TIMEOUT`, `AI_PROVIDER_UNAVAILABLE` | Upstream arXiv outage/circuit open or optional LLM unavailable |

---

## 2. Canonical Shared DTOs

### `PaperSummaryDTO`
```json
{
  "arxiv_id": "1706.03762",
  "latest_version": "v7",
  "title": "Attention Is All You Need",
  "abstract": "The dominant sequence transduction models...",
  "authors": [
    { "name": "Ashish Vaswani", "affiliations": [] }
  ],
  "primary_category": "cs.CL",
  "categories": ["cs.CL", "cs.LG"],
  "published_at": "2017-06-12T17:57:34Z",
  "updated_at": "2023-08-02T00:00:00Z",
  "doi": null,
  "journal_ref": null,
  "comments": "15 pages, 5 figures",
  "abs_url": "https://arxiv.org/abs/1706.03762",
  "pdf_url": "https://arxiv.org/pdf/1706.03762",
  "provenance": "arxiv_native_metadata"
}
```

### `DatasetProvenanceDTO` (Mandatory on Analytics & Topic Clusters)
```json
{
  "source": "arXiv Query API + Local PostgreSQL Index",
  "query_scope": "cat:cs.AI AND submittedDate:[202201010000 TO 202612152359]",
  "sample_size": 500,
  "native_total_available": 14280,
  "date_range": { "from": "2022-01-01", "to": "2026-12-15" },
  "limitations": [
    "Covers arXiv preprints only; excludes non-arXiv journals.",
    "Statistics reflect the analyzed sample slice, not global citation impact."
  ]
}
```

---

## 3. Complete Endpoint Matrix

### 3.1 Engine 1 — Research Discovery
| Method & Path | Request Schema | Response Schema | Notes |
|---|---|---|---|
| `GET /api/v1/papers/search` | Query params: `q`, `field` (`all\|ti\|au\|abs\|cat\|jr\|co\|rn\|id`), `cat`, `date_from`, `date_to`, `sort_by` (`relevance\|submittedDate\|lastUpdatedDate`), `sort_order`, `start`, `max_results` (`<=100`), `mode` (`keyword\|semantic\|hybrid`), `has_doi`, `has_journal_ref`, `updated_from`, `updated_to` | `SearchResponseDTO`: `native_total_results`, `filtered_count`, `filter_provenance` (`native[]` vs `dataset[]`), `cached`, `degraded`, `papers[]` | Uses singleflight + 3s throttle on cache miss |
| `POST /api/v1/papers/advanced-search` | `AdvancedSearchRequest`: `ast` (boolean group tree), `categories[]`, `date_from`, `date_to`, `sort_by`, `sort_order`, `start`, `max_results`, `dataset_filters` | `SearchResponseDTO` + `compiled_search_query` + `arxiv_query_url` | Compiles safe AST via `query_builder.py` |
| `GET /api/v1/papers/recent` | Query: `cat`, `limit` (`<=100`) | `RecentPapersResponseDTO`: `feed_updated_at`, `papers[]` | Backed by RSS Atom cache / `submittedDate` |
| `GET /api/v1/papers/{arxiv_id}` | Path: canonical/versioned ID | `PaperDetailDTO` (adds `license_uri`, `versions[]`, `keywords[]`, `missing_fields[]`) | Lazily enriches via OAI-PMH `arXivRaw` |
| `GET /api/v1/papers/{arxiv_id}/versions` | Path: `arxiv_id` | `PaperVersionsDTO`: `arxiv_id`, `license_uri`, `versions[]` | Cached from OAI-PMH `GetRecord` |
| `GET /api/v1/categories` | Optional `archive` filter | `CategoryTaxonomyDTO`: `archives[]` + `categories[]` | Served from seeded official taxonomy |
| `GET /api/v1/authors/search` | Query: `name`, `limit` | `AuthorExploreDTO`: `query_name`, `disambiguation_notice`, `papers[]`, `yearly_counts[]`, `coauthors[]`, `categories[]` | Includes homonym caveat |

### 3.2 Engine 2 — Research Intelligence
| Method & Path | Request Schema | Response Schema | Notes |
|---|---|---|---|
| `GET /api/v1/papers/{arxiv_id}/similar` | Query: `limit` (`<=25`), `include_user_profile` | `RecommendationsDTO`: `seed_arxiv_id`, `items[]` (`paper`, `score`, `reasons[]`) | Hybrid `pgvector` + TF-IDF + category/author |
| `GET /api/v1/recommendations/personalized` | Auth required; `limit` | `RecommendationsDTO` | Uses saved papers, reading history, interests |
| `POST /api/v1/topics/explore` | `TopicExploreRequest`: `topic`, `sample_limit` (`<=300`) | `TopicExploreDTO`: `clusters[]`, `top_keywords[]`, `emerging_terms[]`, `methodologies[]`, `papers[]`, `dataset_meta` | LLM-free (`BERTopic`/`HDBSCAN` + `KeyBERT`) |
| `POST /api/v1/topics/gaps` | `TopicGapRequest`: `topic`, `sample_limit` | `TopicGapDTO`: `gap_candidates[]` (`label`, `evidence_arxiv_ids[]`, `sparsity_signal`), `disclaimer`, `dataset_meta` | Strictly evidence-based hypotheses |

### 3.3 Engine 3 — Research Analytics
| Method & Path | Request Schema | Response Schema | Notes |
|---|---|---|---|
| `GET /api/v1/analytics/trends` | Query: `q`, `cat`, `date_from`, `date_to`, `collection_id` | `TrendsAnalyticsDTO`: `yearly_counts[]`, `yoy_growth[]`, `dataset_meta` | `Pandas`/`NumPy` aggregation |
| `GET /api/v1/analytics/categories` | Query: `q`, `date_from`, `date_to` | `CategoryAnalyticsDTO`: `distribution[]`, `cooccurrence_matrix[]`, `dataset_meta` | Bar/donut/heatmap data |
| `GET /api/v1/analytics/keywords` | Query: `q`, `cat`, `top_n` | `KeywordAnalyticsDTO`: `top_keywords[]`, `emerging_keywords[]`, `network_edges[]`, `dataset_meta` | `KeyBERT`/`TF-IDF` + `NetworkX` |

### 3.4 Engine 4 — Document Intelligence
| Method & Path | Request Schema | Response Schema | Notes |
|---|---|---|---|
| `GET /api/v1/papers/{arxiv_id}/pdf-stream` | Auth required | Binary `application/pdf` stream (`Cache-Control: no-store`) or `409`/`302` policy info | Checks `license_uri` first |
| `POST /api/v1/papers/compare` | `CompareRequest`: `arxiv_ids` (`2..5`), `extract_full_text` (`bool`) | `ComparisonMatrixDTO`: `papers[]`, `dimensions[12]` (each cell carries `value`, `provenance`, `page_ref`) | Missing fields explicitly `"Unavailable"` |
| `POST /api/v1/papers/summarize` | Auth + AI opt-in; `arxiv_id`, `mode` (`summarize\|simplify`) | `AIInsightDTO`: `summary`, `is_ai_generated: true`, `source_scope`, `model_name` | Optional AI layer |
| `POST /api/v1/papers/ask` | Auth + AI opt-in; `arxiv_id`, `question` | `PaperQADTO`: `answer`, `citations[]` (`page`, `excerpt`), `is_ai_generated: true` | Grounded in `PyMuPDF` text |

### 3.5 Engine 5 — Research Workspace & Auth
| Method & Path | Request Schema | Response Schema | Notes |
|---|---|---|---|
| `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout` | Credentials / Refresh cookie | `AuthTokenDTO` (`access_token`, `user`) + HTTP-only refresh cookie | Argon2id + JWT rotation |
| `GET/PATCH /api/v1/users/me` | Profile/preferences patch | `UserProfileDTO` | Interests, citation default, AI opt-in |
| `POST /api/v1/library/save`, `GET /api/v1/library`, `PATCH/DELETE /api/v1/library/{id}` | `SavePaperRequest` (`arxiv_id`, `reading_status`, `is_favorite`, `tags[]`) | `LibraryListDTO` / `SavedPaperDTO` | 5 reading statuses + progress |
| `POST/GET/PATCH/DELETE /api/v1/collections` | `CollectionRequest` (`name`, `parent_id`, `paper_ids[]`) | `CollectionDTO` | Nested project folders |
| `POST/GET/PATCH/DELETE /api/v1/notes` | `NoteRequest` (`arxiv_id`, `type`: `note\|highlight\|bookmark`, `page`, `content`, `rects`) | `WorkspaceAnnotationDTO` | Scoped to `user_id` |
| `POST/GET/PATCH/DELETE /api/v1/reviews` | `ReviewRequest` + `/entries` matrix rows | `LiteratureReviewDTO` | 12-dimension review matrix |
| `POST /api/v1/citations/generate` | `CitationRequest`: `arxiv_ids[]`, `format` (`apa\|ieee\|mla\|harvard\|chicago\|bibtex\|ris`) | `CitationResponseDTO`: `items[]` (`formatted`, `missing_fields[]`) | Deterministic; never fabricates |
| `POST /api/v1/exports` | `ExportRequest`: `review_id` or `arxiv_ids[]`, `format` (`csv\|xlsx\|pdf`) | Streaming `text/csv`, `.xlsx`, or `application/pdf` attachment | Sanitized filenames |

### 3.6 Engine 6 — Research Monitoring & Admin
| Method & Path | Request Schema | Response Schema | Notes |
|---|---|---|---|
| `POST/GET/PATCH/DELETE /api/v1/subscriptions` | `SubscriptionRequest` (`alert_type`, `query_value`, `frequency`) | `SubscriptionDTO` | Topic, author, category, keyword |
| `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read` | Pagination / read toggle | `NotificationListDTO` (`unread_count`, `items[]`) | Deduplicated matches |
| `GET /api/v1/admin/monitoring` | Admin role required | `MonitoringOverviewDTO`: `sync_logs[]`, `api_request_logs[]`, `circuit_breaker_state` | Operational observability |
| `GET /health`, `GET /health/ready` | None | `{"status":"ok"}` / DB + Redis + Celery readiness checks | Used by Docker/load balancers |
