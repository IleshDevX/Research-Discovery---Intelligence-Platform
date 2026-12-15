# Module Architecture — Engines, Integration Gateway & Ownership

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-03  
> **Acceptance Gate Coverage:** Defines **Responsibilities, Dependencies, Interfaces, Data Ownership, and Failure-Handling Behavior** for every module.

---

## 1. Dependency Rules & Package Boundaries

```text
api/v1/endpoints  ──▶  engines/*  ──▶  repositories/*  ──▶  models/* (PostgreSQL + pgvector)
                           │
                           ├──▶  integrations/arxiv/* (Discovery & Monitoring only)
                           └──▶  core/* (config, security, cache, exceptions, logging)
```

* **Strict Rule 1:** Engines **never** import another engine's private repositories or internal helpers directly; cross-engine communication happens only through defined public Engine Service interfaces (`Protocol`/service facades) or shared read-only DTOs.
* **Strict Rule 2:** Only `integrations/arxiv/` may perform outbound HTTP calls to `*.arxiv.org`.
* **Strict Rule 3:** Only `DocumentEngine` (Engine 4) may invoke optional LLM clients, gated by `settings.AI_ENABLED` and `user.ai_features_enabled`.

---

## 2. Centralized arXiv Integration Gateway (`app/integrations/arxiv/`)

| Module | Responsibilities | Dependencies | Public Interface | Data Ownership | Failure Handling |
|---|---|---|---|---|---|
| **`rate_limiter.py`** | Enforces global $\ge 3.0\text{s}$ inter-request delay, single-connection mutex, and singleflight deduplication across FastAPI + Celery. | `redis.asyncio`, `core.config` | `async with throttle.acquire(key): ...` | Redis keys `rl:arxiv:*`, `sf:arxiv:*` | Releases lock on exception via `finally`; fails fast with `ThrottleTimeoutError` (HTTP `503`) if queue wait > `25s`. |
| **`client.py`** | Single async `HTTPX` transport for Query API; injects polite `User-Agent`; runs retry/backoff & circuit breaker; writes audit logs. | `httpx`, `rate_limiter`, `core.logging` | `fetch_atom(params: dict) -> bytes` | Redis `cb:arxiv:*`, writes `api_request_logs` | Retries `429`/`503`/timeouts (max 3, honoring `Retry-After`); trips circuit breaker after 5 consecutive failures. |
| **`query_builder.py`** | Compiles structured search AST (`AND`/`OR`/`ANDNOT`, 9 fields, phrases, `submittedDate`) into valid URL-safe `search_query`. | `pydantic`, `core.exceptions` | `compile_query(ast: QueryAST) -> str` | None (stateless) | Rejects unsupported prefixes (e.g., `lastUpdatedDate:` in query) with `422 ValidationError`. |
| **`parser.py`** | Safely parses Atom 1.0, OpenSearch, `arxiv:` extensions, and RSS XML via `defusedxml`; detects `<id>http://arxiv.org/api/errors#...</id>`. | `defusedxml`, `feedparser` | `parse_atom_feed(xml_bytes) -> ParsedFeed` | None (stateless) | Blocks XXE/XML bombs (`DefusedXmlException` -> `UpstreamParseError`); converts Atom error entries to `ArxivQueryError`. |
| **`normalizer.py`** | Normalizes IDs (legacy, modern, versioned), collapses title whitespace, preserves `id_list` caller order (`DEC-010`), flags absent fields as `None`. | `schemas.paper` | `normalize_entries(entries, requested_ids?) -> list[PaperDTO]` | None (stateless) | Drops malformed entries only with structured warning log; never fabricates missing DOI/journal/affiliation. |
| **`oai_client.py`** | Executes `GetRecord` (`arXivRaw`) and `ListRecords` (`arXiv`, `resumptionToken`) with `>=60s` timeout (`DEC-009`). | `httpx`, `rate_limiter`, `defusedxml` | `get_record_raw(arxiv_id)`, `harvest_records(from_date, token?)` | Updates `sync_logs` | Uses `60s` read timeout; stores last `resumptionToken` on error for resume; degrades gracefully if unavailable. |
| **`rss_client.py`** | Fetches & parses daily `rss.arxiv.org/atom/<cats>` (`+`-joined); handles 0-entry skipDays (`KI-005`). | `httpx`, `rate_limiter`, `parser` | `fetch_category_feed(categories: list[str]) -> list[FeedItem]` | None (stateless) | Treats HTTP `200` with 0 items as normal no-op; logs transient `5xx` to `sync_logs` without crashing Celery beat. |

---

## 3. Six Modular Backend Engines (`app/engines/`)

### Engine 1 — Research Discovery (`app/engines/discovery/`)
* **Responsibilities:** Simple/topic search, advanced boolean search, native vs. dataset filtering, pagination, paper details, OAI-PMH version enrichment, official taxonomy browsing, author lookup, search history.
* **Dependencies:** `integrations/arxiv/*`, `repositories.paper_repo`, `repositories.history_repo`, Redis cache.
* **Public Interfaces:** `search_papers()`, `advanced_search()`, `get_paper_details()`, `get_paper_versions()`, `list_categories()`, `explore_author()`.
* **Data Ownership:** `papers`, `paper_versions`, `authors`, `paper_authors`, `categories`, `paper_categories`, `search_history` + Redis `arxiv:search:*`, `arxiv:paper:*`.
* **Failure Handling:** On Query API outage/circuit open, falls back to local PostgreSQL FTS over cached `papers` with `degraded=true` metadata flag; clamps pagination cleanly within arXiv's `30,000` offset limit.

### Engine 2 — Research Intelligence (`app/engines/intelligence/`)
* **Responsibilities:** Text preprocessing, `TF-IDF` & `KeyBERT` keyword extraction, `Sentence Transformers` (`all-MiniLM-L6-v2`) embedding generation, `pgvector` semantic search, Reciprocal Rank Fusion (RRF) hybrid scoring, explainable similar paper recommendations, `BERTopic`/`LDA` + `HDBSCAN` topic clustering, evidence-based potential research gap signals.
* **Dependencies:** `DiscoveryEngine` (read-only candidate retrieval), `repositories.intelligence_repo`, `sentence-transformers`, `keybert`, `bertopic`, `hdbscan`, `scikit-learn`.
* **Public Interfaces:** `semantic_search()`, `recommend_similar(arxiv_id)`, `recommend_for_user(user_id)`, `explore_topic(topic)`, `detect_potential_gaps(corpus_scope)`.
* **Data Ownership:** `paper_embeddings` (`pgvector` `VECTOR(384)`), `paper_keywords`.
* **Failure Handling:** If corpus sample `< 20` papers for clustering, falls back to deterministic `TF-IDF` keyword grouping with explicit `"Insufficient sample for dense clustering"` notice; runs batch embedding in Celery to prevent API OOM/blocking.

### Engine 3 — Research Analytics (`app/engines/analytics/`)
* **Responsibilities:** Temporal submission trends, YoY growth rates, category/topic distributions, active author rankings, keyword velocity, `NetworkX` co-author & keyword co-occurrence networks, mandatory dataset scope & sampling provenance banners.
* **Dependencies:** `DiscoveryEngine` / `repositories.paper_repo`, `repositories.intelligence_repo`, `pandas`, `numpy`, `networkx`, Redis cache.
* **Public Interfaces:** `compute_trends(scope)`, `compute_category_distribution(scope)`, `compute_keyword_analytics(scope)`, `compute_author_network(scope)`.
* **Data Ownership:** Read-only across `papers`, `paper_categories`, `paper_authors`, `paper_keywords`; owns Redis `analytics:*` cache keys.
* **Failure Handling:** Zero-record scopes return structured empty chart DTOs (`total=0`) rather than divide-by-zero errors; strictly emits `dataset_meta` (`query`, `sample_size`, `date_range`, `limitations`) on every response.

### Engine 4 — Document Intelligence (`app/engines/document/`)
* **Responsibilities:** License-checked ephemeral PDF streaming for `PDF.js`, on-demand ephemeral `PyMuPDF` text/section extraction, 12-dimension side-by-side paper comparison (`saved_comparisons`), and **optional** opt-in LLM summarization, abstract simplification, methodology extraction, and grounded Q&A.
* **Dependencies:** `DiscoveryEngine` (metadata & `license_uri`), `WorkspaceEngine` (auth/AI opt-in check), `pymupdf`, `httpx` (ephemeral PDF fetch), optional LLM adapter (`Groq`/compatible).
* **Public Interfaces:** `stream_pdf(arxiv_id, user)`, `compare_papers(arxiv_ids, extract_full_text)`, `summarize_paper(arxiv_id, user)`, `ask_paper(arxiv_id, question, user)`.
* **Data Ownership:** `saved_comparisons`, `paper_ai_insights` (strictly tagged `is_ai_generated=true`, `source_scope`, `model_name`).
* **Failure Handling:** Restrictive licenses or upstream PDF timeouts fall back cleanly to canonical `https://arxiv.org/pdf/<id>` redirect/link; unextracted comparison cells explicitly return `"Unavailable"`; LLM timeout/unconfigured key returns deterministic extractive fallback or `503` without affecting non-AI flows.

### Engine 5 — Research Workspace (`app/engines/workspace/`)
* **Responsibilities:** User registration/auth/profiles, personal research library, favorites, nested project folders/collections, tags, 5 reading statuses, reading notes/highlights/bookmarks/progress, Literature Review Matrix, 7-format deterministic Citation Generator, CSV/XLSX/PDF exports, user dashboard & settings.
* **Dependencies:** `DiscoveryEngine` (hydrates `papers` on save), `repositories.workspace_repo`, `passlib/argon2`, `pyjwt`, `openpyxl`, `reportlab`/`weasyprint`.
* **Public Interfaces:** `register/login/refresh`, `save_paper()`, `manage_collections()`, `upsert_note/highlight/bookmark()`, `manage_reviews()`, `generate_citations()`, `export_review()`.
* **Data Ownership:** `users`, `user_profiles`, `refresh_tokens`, `saved_papers`, `collections`, `collection_papers`, `tags`, `paper_tags`, `research_notes`, `reading_progress`, `research_projects`, `literature_reviews`, `review_entries`.
* **Failure Handling:** Enforces strict `user_id` ownership checks (`403`/`404`); citation formatter returns explicit `missing_fields[]` warnings when `doi` or `journal_ref` is `NULL`; transactional rollback on multi-table folder/review writes.

### Engine 6 — Research Monitoring (`app/engines/monitoring/`)
* **Responsibilities:** Topic/author/category/keyword research alert subscriptions, Celery daily RSS & polled alert matching, deduplicated user notifications, sync watermark tracking, upstream arXiv audit logs, and `/health` + `/health/ready` checks.
* **Dependencies:** `integrations/arxiv/rss_client`, `integrations/arxiv/client`, `DiscoveryEngine`, `repositories.monitoring_repo`, PostgreSQL, Redis.
* **Public Interfaces:** `create_subscription()`, `run_alert_sync()`, `list_notifications()`, `mark_read()`, `get_system_health()`.
* **Data Ownership:** `subscriptions`, `notifications`, `sync_logs`, `api_request_logs`.
* **Failure Handling:** Idempotent `UNIQUE(subscription_id, arxiv_id)` prevents duplicate notifications; `/health/ready` checks PostgreSQL (`SELECT 1`), Redis (`PING`), and Celery/circuit-breaker status cleanly without exposing secrets.
