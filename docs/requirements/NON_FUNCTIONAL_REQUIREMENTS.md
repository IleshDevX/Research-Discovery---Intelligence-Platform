# Non-Functional Requirements — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-04

---

## 1. arXiv Policy, Rate-Limit & Legal Compliance (`NFR-COMP`)

* **NFR-101 (Global 3-Second Rate Limit):** All outbound HTTP requests to `export.arxiv.org`, `oaipmh.arxiv.org`, and `rss.arxiv.org` across all FastAPI instances and Celery workers shall pass through a single Redis-coordinated rate limiter enforcing $\ge 3.0\text{ seconds}$ between consecutive requests and single active connection concurrency.
* **NFR-102 (Zero Direct Frontend Calls):** The React frontend shall never send HTTP requests directly to any `arxiv.org` API endpoint; all research data flows through backend REST endpoints (`/api/v1/*`).
* **NFR-103 (No Bulk PDF Redistribution):** The platform shall store descriptive metadata (CC0 1.0) and derived analytical vectors only. Full-text PDFs shall never be publicly mirrored, cached for third-party download, or stored permanently in PostgreSQL/object storage.
* **NFR-104 (Per-Paper License Enforcement):** Document streaming and ephemeral `PyMuPDF` extraction shall inspect `license_uri` (harvested via OAI-PMH `arXivRaw`) and respect copyright/distribution constraints, falling back to canonical `arxiv.org/pdf/<id>` links whenever required.
* **NFR-105 (Official Attribution):** Every page footer and `/about` shall display *"Research data powered by arXiv — Thank you to arXiv for use of its open access interoperability"* without implying official arXiv endorsement.

---

## 2. Security & Privacy (`NFR-SEC`)

* **NFR-201 (XML Parsing Hardening):** All Atom 1.0, OAI-PMH, and RSS XML payloads shall be parsed via `defusedxml` (disabling DTDs, external entities/XXE, and billion-laughs expansion) before normalization.
* **NFR-202 (Authentication & Password Security):** Passwords shall be hashed using Argon2id (or bcrypt with strong work factor). Sessions shall use short-lived signed JWT access tokens and rotated HTTP-only, `SameSite=Lax`, `Secure` refresh cookies.
* **NFR-203 (Secret Isolation):** Database URLs, Redis URLs, JWT signing keys, and optional LLM API keys (`GROQ_API_KEY`, etc.) shall reside solely in backend environment variables and never be bundled into Vite frontend assets or API error payloads.
* **NFR-204 (Input Validation & Injection Prevention):** All REST request parameters, AST query builders, and file export filenames shall be validated via Pydantic v2 schemas; all SQL queries shall use parameterized SQLAlchemy expressions.
* **NFR-205 (Tenant Data Isolation):** All personal library, collection, note, highlight, bookmark, literature review, and alert endpoints shall enforce `user_id == current_user.id` authorization checks (returning HTTP `403`/`404` on unauthorized access).
* **NFR-206 (API Abuse Protection):** Public search, analytics, and auth endpoints shall enforce IP/user rate limiting via Redis to protect backend resources and prevent upstream arXiv quota exhaustion.

---

## 3. Reliability, Resilience & Fault Tolerance (`NFR-REL`)

* **NFR-301 (Response Caching & Singleflight Coalescing):** Identical normalized arXiv queries shall be cached in Redis (configurable TTL, e.g., 15–60 min for search, 24h for paper details) and coalesced via singleflight locks so simultaneous identical requests generate only one upstream arXiv call.
* **NFR-302 (Retry & Backoff):** Transient upstream errors (`HTTP 429`, `HTTP 503`, network timeouts) shall trigger exponential backoff with jitter, honoring upstream `Retry-After` headers up to bounded retry limits.
* **NFR-303 (Graceful Degradation):** If arXiv endpoints are temporarily unreachable or rate-limited, the platform shall serve cached PostgreSQL/Redis records with a clear staleness indicator or display an actionable retry state without crashing.
* **NFR-304 (Circuit Breaker):** Repeated consecutive upstream arXiv failures shall trip a Redis-backed circuit breaker, short-circuiting failing calls cleanly and alerting health checks.

---

## 4. Performance & Scalability (`NFR-PERF`)

* **NFR-401 (Interactive Latency Targets):**
  * Redis-cached search responses: $< 500\text{ ms}$ (p95).
  * Local PostgreSQL + `pgvector` semantic search (indexed): $< 800\text{ ms}$ (p95).
  * Uncached live arXiv query (single slot available): $\le 3.5\text{ s}$ plus upstream latency; queue wait estimate surfaced if multiple requests are pending.
* **NFR-402 (Pagination & Batch Guardrails):** Search pagination shall enforce `1 <= max_results <= 200` for interactive UI requests (hard protocol ceiling `2000` per request, `start + max_results <= 30000`) and offload multi-hundred-paper harvesting/clustering to Celery workers or OAI-PMH syncs.
* **NFR-403 (Async I/O & Non-Blocking Compute):** FastAPI shall use async SQLAlchemy, async Redis, and async `HTTPX`, delegating heavy ML tasks (`Sentence Transformers` batch encoding, `BERTopic`/`HDBSCAN`, `PyMuPDF` extraction, PDF/XLSX export) to Celery workers or bounded thread pools.

---

## 5. Data Integrity, Provenance & AI Governance (`NFR-DATA`)

* **NFR-501 (Strict Provenance Tagging):** Every data field and intelligence output shall carry explicit origin metadata: `arXiv Native Metadata`, `Application Deterministic / NLP`, or `Optional AI-Generated`.
* **NFR-502 (No Fabricated Metrics):** Citation counts, h-index, journal impact factors, missing DOIs, and missing affiliations shall never be synthesized or interpolated.
* **NFR-503 (LLM Independence):** Disabling optional LLM configuration (`AI_ENABLED=false` or no LLM API key) shall leave Stages 1–3 discovery, semantic search, recommendations, clustering, analytics, library, citations, and alerts 100% operational.
* **NFR-504 (Evidence Grounding):** Potential research gap outputs and optional AI answers must attach source `arxiv_id` references and disclose sample boundaries.

---

## 6. Usability, Accessibility & Maintainability (`NFR-UX`, `NFR-OPS`)

* **NFR-601 (Clean Light Academic UI):** Consistent light-mode palette, readable line lengths (`65–75ch` for abstracts/notes), high-contrast text ($\ge 4.5:1$ contrast ratio), and WCAG 2.1 AA keyboard navigation across all 18 pages.
* **NFR-602 (Responsive Breakpoints):** Full usability across Desktop ($\ge 1280\text{px}$), Tablet ($768\text{px}–1279\text{px}$), and Mobile ($360\text{px}–767\text{px}$) viewports with collapsible filter sidebars.
* **NFR-603 (Explicit UI Feedback States):** Every async view shall implement skeleton loaders, informative empty states, and structured error banners.
* **NFR-604 (Observability & Modularity):** Strict 6-engine package boundaries (`discovery`, `intelligence`, `analytics`, `document`, `workspace`, `monitoring`), structured JSON logs with correlation IDs, `/health` and `/health/ready` endpoints, and automated CI checks (`Pytest`, `Ruff`, `Mypy`/type checks, `Vitest`, `Playwright`).
