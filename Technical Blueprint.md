# Master Technical Blueprint: Research Discovery & Intelligence Platform (arXiv API)

> **Status:** Master Planning & Architecture Specification (Pre-Implementation)  
> **Primary & Sole External Research Source:** Official arXiv Services (`export.arxiv.org`, `oaipmh.arxiv.org`, `rss.arxiv.org`)  
> **UI Theme:** Clean Light-Theme Academic Interface (`Tailwind CSS` + `shadcn/ui`)  
> **Delivery Strategy:** 3 Progressive Versions · 6 Stages · 30 Sequential Phases (each implemented and tested before advancing)

---

## 1. Product Vision & Lifecycle Coverage

This platform is an end-to-end **Research Discovery & Intelligence Platform** supporting the complete academic research workflow:

```text
Discover (Topic / Search) → Filter & Recommend → Explore (Categories / Authors / Topics)
→ Read & Extract → Compare & Analyze → Identify Potential Gaps → Organize & Cite → Literature Review
```

**Core Principles:**
1. **arXiv as Sole External Paper Source:** All external paper metadata, feeds, and canonical links originate exclusively from official arXiv endpoints (`Query API`, `OAI-PMH`, `RSS`). The frontend never calls arXiv directly.
2. **Core Intelligence Without Mandatory LLMs:** Semantic search, keyword extraction, topic clustering, author/keyword graphs, trend analytics, and hybrid recommendations run locally using deterministic algorithms and open ML/NLP (`Sentence Transformers`, `pgvector`, `Scikit-learn`, `BERTopic`/`LDA`, `HDBSCAN`, `NetworkX`, `KeyBERT`). Generative AI (`Groq` or another LLM provider) is strictly an **optional, clearly badged enhancement layer**.
3. **Zero Metadata Fabrication & Evidence-Based Gaps:** Missing DOIs, journal references, affiliations, and citation counts are never fabricated. Research gap suggestions remain **evidence-based hypotheses** derived from retrieved clusters/abstracts rather than claims of definitive global novelty.
4. **Full Policy & Copyright Compliance:** Respects arXiv's global 3-second single-connection rate limit, CC0 1.0 metadata reuse terms, required attribution, and per-paper e-print licensing (never mirroring/redistributing all PDFs).

---

## 2. Official arXiv API Capability & Limitation Analysis

### 2.1 Three-Service arXiv Architecture

| Service | Endpoint | Role in Platform |
|---|---|---|
| **arXiv Query API** | `https://export.arxiv.org/api/query` | Live keyword/boolean search, author/category queries, `submittedDate` ranges, native sorting/pagination, `id_list` lookup |
| **arXiv OAI-PMH v2.0** | `https://oaipmh.arxiv.org/oai` | Bulk & incremental nightly metadata harvesting (`oai_dc`, `arXiv`, `arXivRaw`), authentic `v1..vN` version histories, license URIs, local index sync |
| **arXiv RSS / Atom Feeds** | `https://rss.arxiv.org/rss/<cats>` & `/atom/<cats>` | Daily new-submission monitoring (~midnight EST Mon–Fri; empty weekends/holidays) for category subscriptions & alerts |

### 2.2 Complete API Capability-to-Feature Mapping

| arXiv Capability | Native API Behavior | Platform Feature Mapping |
|---|---|---|
| `search_query` | Boolean query expression (`AND`, `OR`, `ANDNOT`, `"exact phrase"`, `%28...%29` grouping) | Core Research Search Engine & Visual Query Builder |
| `ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all` | 9 documented field prefixes | Field-scoped search, Author Explorer (`au`), Category Explorer (`cat`), Journal/Report/Comment filters |
| `submittedDate:[YYYYMMDDHHMM TO YYYYMMDDHHMM]` | GMT/UTC submission timestamp window | Native submission date & year-range filtering |
| `id_list` & Version IDs (`2303.08774v1`) | Comma-separated paper lookup / filter | Individual/batch paper retrieval & version-pinned lookup |
| `start`, `max_results` | 0-based offset; max 2,000/req, 30,000 max offset | Pagination & configurable results per page |
| `sortBy` (`relevance`, `submittedDate`, `lastUpdatedDate`) + `sortOrder` | Server-side result ordering | Relevance, Newest, Oldest, and Recently Updated sorting |
| Atom 1.0 + OpenSearch + `arxiv:` XML namespaces | `<totalResults>`, `<primary_category>`, `<affiliation>`, `<doi>`, `<journal_ref>`, `<comment>` | Normalized Paper Details, Search counts, Citation metadata |
| OAI-PMH (`arXivRaw` & incremental `from`/`until`) | Full version logs, license URIs, bulk sync | Local PostgreSQL metadata index, Paper Version Explorer, Historical Analytics |
| RSS / Atom Daily Feeds | Category/archive announcement streams | Research Discovery Alerts & daily feed ingestion |

### 2.3 Hard Constraints & Engineering Mitigations

| Constraint | Engineering Solution |
|---|---|
| **1 req / 3s across entire infrastructure + single connection** | Centralized Redis-coordinated global request queue (`rate_limiter.py`) + singleflight deduplication across FastAPI & Celery |
| **Repeated queries are slow & risk rate bans** | Redis response caching + local PostgreSQL metadata index populated via OAI-PMH & lazy search caching |
| **No `lastUpdatedDate:` search prefix** | Native `sortBy=lastUpdatedDate`; application-level date-window filter on fetched slices or OAI-PMH `datestamp` queries |
| **No `has_doi` / `has_journal_ref` native filters** | Explicit application-level post-filters clearly badged as *Dataset Filter* vs. *Native arXiv Filter* |
| **No native citation counts or impact factors** | Never fabricate metrics; show `Not available in arXiv metadata` |
| **No native semantic search, clustering, or gap detection** | Application-level NLP/ML pipeline (`Sentence Transformers` + `pgvector` + `BERTopic`/`HDBSCAN` + `NetworkX`) |
| **Restricted PDF redistribution** | Store descriptive metadata only; verify `license_uri`; stream/render via `PDF.js` with canonical `arxiv.org/abs/<id>` & `arxiv.org/pdf/<id>` links |

---

## 3. Recommended Technology Stack

| Layer | Technology |
|---|---|
| **Frontend** | React.js + TypeScript, Tailwind CSS + `shadcn/ui`, `PDF.js` (viewer), `Recharts` (analytics) |
| **Backend** | Python + FastAPI, `HTTPX` (async HTTP), `defusedxml` + `Feedparser` (safe XML/Atom/RSS parsing) |
| **Database & Vectors** | PostgreSQL + `pgvector`, SQLAlchemy (async), Alembic migrations |
| **Caching & Background Jobs** | Redis + Celery (RSS monitoring, OAI-PMH sync, embedding/clustering jobs) |
| **Data, ML & Non-LLM NLP** | `Pandas`, `NumPy`, `Scikit-learn`, `Sentence Transformers`, `KeyBERT`, `BERTopic` / `LDA`, `HDBSCAN`, `NetworkX` |
| **Document Extraction** | `PyMuPDF` (ephemeral extraction on permitted papers for comparison/Q&A) |
| **Optional AI Layer** | Pluggable LLM provider (`Groq` or OpenAI-compatible/local endpoint) — disabled/optional by default |
| **Testing & Deployment** | `Pytest`, `Vitest`, `Playwright` · Docker + Vercel (Frontend) + Persistent Backend Hosting |

---

## 4. Six-Engine Modular System Architecture

```mermaid
flowchart TD
    FE["React + TS + Tailwind + shadcn/ui SPA\n(18 Pages · PDF.js · Recharts · Light Academic Theme)"]
    API["FastAPI API Gateway\n(Auth · Validation · Rate Limits · Health)"]

    subgraph Engines["Six Modular Backend Engines"]
        E1["Engine 1: Research Discovery\nSearch, Query Builder, Categories, Authors, Versions"]
        E2["Engine 2: Research Intelligence\nSemantic Search, KeyBERT, Similar Papers, Clustering, Gap Suggestions"]
        E3["Engine 3: Research Analytics\nTrends, Category & Author Activity, Keyword Freq, YoY Growth"]
        E4["Engine 4: Document Intelligence\nPDF.js Stream, PyMuPDF Extraction, Comparison, Optional AI Q&A/Summary"]
        E5["Engine 5: Research Workspace\nLibrary, Collections, Notes, Progress, Lit Review Matrix, Citations & Exports"]
        E6["Engine 6: Research Monitoring\nSubscriptions, Alerts, RSS Sync, OAI-PMH Health & Logs"]
    end

    subgraph ArxivLayer["Centralized arXiv Integration Layer (Single Egress)"]
        RL["Global 3s Rate Limiter & Queue (Redis)"]
        Client["HTTPX Client + Retry/Backoff"]
        Parse["defusedxml / Feedparser + Normalizer"]
        OAI["OAI-PMH Client"]
        RSS["RSS Client"]
    end

    Celery["Celery Workers\n(OAI Sync · RSS Poll · Embeddings · Clustering)"]
    PG[("PostgreSQL + pgvector\nMetadata, Vectors, Workspace, Logs")]
    Redis[("Redis\nQuery Cache · Singleflight · Broker")]
    ArXiv[("Official arXiv\nQuery API · OAI-PMH · RSS")]

    FE -->|"REST JSON"| API --> Engines
    Engines --> PG
    Engines --> Redis
    E1 & E6 --> Client & OAI & RSS
    Celery --> Engines
    Celery --> RL
    Client & OAI & RSS --> RL --> ArXiv
    ArXiv --> Parse --> PG
```

### 4.1 Hybrid Search & Intelligence Pipeline (No LLM Required)

```mermaid
flowchart LR
    Q["Student Query\n(e.g. 'Machine Learning for Logistics Delay Prediction')"]
    QB["Structured Query Compiler\n(all:'machine learning' OR ...) AND ..."]
    K["Keyword Search\n(arXiv Query API + Local Postgres FTS)"]
    S["Semantic Search\n(Sentence Transformers + pgvector Cosine)"]
    F["Hybrid Fusion & Re-ranking\n(BM25/arXiv Relevance + Semantic Score + User Interests)"]
    Out["Ranked Papers + Cluster Topics +\nTF-IDF/KeyBERT Keywords + Evidence-Based Gap Signals"]

    Q --> QB --> K --> F
    Q --> S --> F
    F --> Out
```

---

## 5. Project Folder Structure

> **Legacy Cleanup Note:** The existing root [index.html](file:///E:/01%20Web%20Devlopment%20Projects/09%20arXiv%20API/index.html) prototype will be archived to `docs/legacy_prototype/index.html` during **Phase 04 (Project initialization and folder structure)**.

```text
research-intelligence-platform/
├── frontend/
│   ├── src/
│   │   ├── components/            # shadcn/ui primitives, layout, skeletons, charts, badges
│   │   ├── layouts/               # Light academic shell, collapsible filter rail, footer
│   │   ├── pages/                 # All 18 platform pages
│   │   ├── features/
│   │   │   ├── search/            # Search bar, Visual Query Builder + raw API preview/test
│   │   │   ├── explorer/          # Topic, Category & Author explorers
│   │   │   ├── analytics/         # Recharts dashboards + dataset scope disclaimers
│   │   │   ├── library/           # Saved papers, collections, folders, tags, statuses
│   │   │   ├── comparison/        # Multi-paper 12-dimension side-by-side matrix
│   │   │   └── literature-review/ # Review matrix, synthesis, CSV/XLSX/PDF export
│   │   ├── services/              # Typed REST client
│   │   ├── hooks/
│   │   ├── stores/
│   │   ├── types/
│   │   └── utils/
│   └── tests/                     # Vitest + Playwright E2E
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI factory, lifespan, CORS, exception handlers
│   │   ├── api/                   # Versioned /api/v1 routers & /health endpoints
│   │   ├── core/                  # Config, Argon2id/JWT security, logging, exceptions
│   │   ├── models/                # SQLAlchemy + pgvector ORM models
│   │   ├── schemas/               # Pydantic v2 DTOs
│   │   ├── repositories/          # Clean DB access layer
│   │   ├── integrations/
│   │   │   └── arxiv/
│   │   │       ├── client.py      # HTTPX async client with backoff/retry
│   │   │       ├── query_builder.py # Structured AST -> arXiv search_query compiler
│   │   │       ├── parser.py      # defusedxml + feedparser Atom/OpenSearch parser
│   │   │       ├── normalizer.py  # Canonical paper/author/category DTO normalizer
│   │   │       ├── rate_limiter.py # Global Redis 3-second throttle + singleflight
│   │   │       ├── oai_client.py  # OAI-PMH v2.0 harvester (arXivRaw versions/licenses)
│   │   │       └── rss_client.py  # rss.arxiv.org daily feed parser
│   │   ├── engines/
│   │   │   ├── discovery/         # Engine 1: Search, filters, versions, categories, authors
│   │   │   ├── intelligence/      # Engine 2: Embeddings, KeyBERT, BERTopic/HDBSCAN, gaps
│   │   │   ├── analytics/         # Engine 3: Pandas/NumPy trends, NetworkX graphs
│   │   │   ├── document/          # Engine 4: PDF.js stream, PyMuPDF, comparison, AI Q&A
│   │   │   ├── workspace/         # Engine 5: Library, notes, reviews, citations, exports
│   │   │   └── monitoring/        # Engine 6: Subscriptions, alerts, sync & API health logs
│   │   ├── workers/               # Celery tasks (OAI sync, RSS polling, embeddings)
│   │   └── utils/
│   ├── migrations/                # Alembic migrations
│   └── tests/                     # Pytest unit & integration suites + XML fixtures
├── database/                      # Init SQL (pgvector extension), seed taxonomy scripts
├── infrastructure/                # Dockerfiles, Nginx/Caddy, CI/CD templates
├── docs/                          # Phase 01 deliverables (01..09) + architecture docs
├── scripts/                       # Connectivity checks, OAI bootstrap scripts
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## 6. Database Architecture (PostgreSQL + pgvector)

Descriptive metadata, derived intelligence, and user workspace data are stored in PostgreSQL; **full-text paper PDFs are never bulk-stored in the database**.

| Table | Purpose & Key Columns |
|---|---|
| `users` | Student/researcher accounts (`id`, `email`, `password_hash`, `full_name`, `ai_enabled`, timestamps) |
| `user_profiles` | Affiliation, `research_interests[]`, default citation style, results-per-page preference |
| `papers` | Canonical CC0 metadata (`arxiv_id` PK, `latest_version`, `title`, `abstract`, `published_at`, `updated_at`, `doi`, `journal_ref`, `comments`, `report_no`, `license_uri`, `abs_url`, `pdf_url`) |
| `paper_versions` | Version timeline from OAI-PMH `arXivRaw` (`paper_id`, `version`, `submitted_at`, `size_str`, `source_type`) |
| `authors` & `paper_authors` | Normalized author records + ordered `paper_authors` (`position`, `affiliation`) |
| `categories` & `paper_categories` | Official arXiv taxonomy (`code`, `archive`, `name`, `description`) + `is_primary` join |
| `paper_embeddings` | `pgvector` `VECTOR(384)` (e.g., `all-MiniLM-L6-v2`) + `model_name` for semantic search & similarity |
| `paper_keywords` | Extracted keywords (`keyword`, `score`, `method`: `tfidf` \| `keybert`) |
| `search_history` | User query string, compiled arXiv query, filter JSON, result count, timestamp |
| `saved_papers` | User library bookmarks (`is_favorite`, `reading_status` enum: `to_read`, `currently_reading`, `completed`, `important`, `under_review`, custom tags) |
| `collections` & `collection_papers` | Nested project folders (`parent_id`) and paper membership |
| `research_notes` | Personal notes, page/section highlights (`rects_json`), and page bookmarks |
| `reading_progress` | `last_page`, `total_pages`, `progress_pct`, `last_opened_at` |
| `research_projects` | Top-level student research projects grouping collections, comparisons, and reviews |
| `literature_reviews` & `review_entries` | Problem statement, research questions, and 12-dimension review matrix rows (`objective`, `methodology`, `datasets`, `algorithms`, `metrics`, `findings`, `limitations`, `gaps`, `provenance`) |
| `saved_comparisons` | Persisted multi-paper side-by-side comparison sets & extracted matrix snapshots |
| `subscriptions` | User alert rules (`topic`, `author`, `category`, `keyword`, frequency, active flag) |
| `notifications` | Alert match inbox (`subscription_id`, `arxiv_id`, `title`, `is_read`, `created_at`) |
| `sync_logs` | OAI-PMH & RSS harvest watermarks, `resumptionToken`, record counts, status |
| `api_request_logs` | Upstream arXiv call audit: endpoint, latency, throttle wait ms, HTTP status, cache hit/miss |

---

## 7. Backend REST API Contract (`/api/v1`)

| Method | Endpoint | Engine / Function |
|---|---|---|
| `POST` | `/api/v1/auth/register`, `/login`, `/refresh`, `/logout` | JWT + Argon2id authentication & session rotation |
| `GET/PATCH` | `/api/v1/users/me` | Profile, research interests, AI opt-in settings |
| `GET` | `/api/v1/papers/search` | Unified keyword/field search + native vs. app filter provenance |
| `POST` | `/api/v1/papers/advanced-search` | Structured boolean query builder + raw arXiv query string preview |
| `GET` | `/api/v1/papers/recent` | Recent submissions via RSS/cached API slices |
| `GET` | `/api/v1/papers/{id}` | Full normalized paper details + license & canonical links |
| `GET` | `/api/v1/papers/{id}/versions` | Authentic `v1..vN` history via OAI-PMH `arXivRaw` |
| `GET` | `/api/v1/papers/{id}/similar` | Hybrid `pgvector` + TF-IDF + category/author recommendations |
| `GET` | `/api/v1/papers/{id}/pdf-stream` | Authenticated ephemeral PDF.js stream (respects license, `no-store`) |
| `GET` | `/api/v1/categories` | Complete arXiv category taxonomy & counts |
| `GET` | `/api/v1/authors/search` | Author discovery, publication timeline, co-author NetworkX stats |
| `POST` | `/api/v1/topics/explore` | Topic explorer: related clusters, KeyBERT keywords, methodologies |
| `POST` | `/api/v1/topics/gaps` | Evidence-based potential research gap suggestions (grounded in cluster analysis) |
| `POST` | `/api/v1/papers/compare` | Side-by-side 12-dimension comparison (`Unavailable` marked explicitly) |
| `POST` | `/api/v1/papers/summarize` | Optional AI/extractive summary (`is_ai_generated` badged) |
| `POST` | `/api/v1/papers/ask` | Optional grounded document Q&A with page/section references |
| `GET` | `/api/v1/analytics/trends` | Submission trends & YoY growth + explicit dataset/sample disclaimer |
| `GET` | `/api/v1/analytics/categories` | Category distribution & cross-category co-occurrence |
| `GET` | `/api/v1/analytics/keywords` | Temporal keyword frequency & emerging topic velocity |
| `POST / GET` | `/api/v1/library/save`, `/api/v1/library` | Save papers, reading status, progress, history, personalized recs |
| `POST/GET/PATCH/DELETE` | `/api/v1/collections` | Nested research project folders & collections |
| `POST/GET/PATCH/DELETE` | `/api/v1/notes` | Personal notes, highlights, and page bookmarks |
| `POST/GET/PATCH/DELETE` | `/api/v1/reviews` | Literature review workspaces & matrix entries |
| `POST` | `/api/v1/citations/generate` | Single/bulk citations: APA, IEEE, MLA, Harvard, Chicago, BibTeX, RIS + missing-field audit |
| `POST` | `/api/v1/exports` | Export literature reviews & paper sets to CSV, Excel (`.xlsx`), and PDF |
| `POST/GET/DELETE` | `/api/v1/subscriptions` | Topic, author, category & keyword research alerts |
| `GET/PATCH` | `/api/v1/notifications` | New paper notifications feed & read state |
| `GET` | `/health`, `/health/ready` | Backend liveness, PostgreSQL/`pgvector`, Redis, Celery & arXiv status |

---

## 8. Complete 18-Page Frontend Navigation

Clean light academic theme (`Inter` + `Source Serif 4` + `JetBrains Mono`, `shadcn/ui` components, responsive desktop/tablet/mobile layouts, loading skeletons, and arXiv attribution footer):

1. **Home (`/`)** — Academic hero search, domain quick-launch chips, recent papers, platform tour.
2. **Research Search (`/search`)** — Search bar, collapsible filter sidebar (**Native vs. Dataset Filter** badges), sortable cards, pagination.
3. **Advanced Search (`/search/advanced`)** — Visual Boolean Query Builder (`AND`/`OR`/`ANDNOT`, groups, all 9 fields, `submittedDate`), live generated query preview + **"Test arXiv API"** raw link.
4. **Research Topic Explorer (`/explore/topics`)** — Broad topic input → BERTopic/HDBSCAN subdomains, KeyBERT keywords, methodologies, emerging areas, evidence-based gap signals.
5. **Research Paper Details (`/papers/:id`)** — Full metadata, affiliations, abstract, version timeline, license/DOI/journal badges, citations, similar papers.
6. **Research Reading Workspace (`/workspace/:id`)** — `PDF.js` viewer (fullscreen, zoom, page jump) + Notes, Highlights, Bookmarks, Progress, and optional grounded Q&A.
7. **Paper Comparison (`/compare`)** — 2–5 papers side-by-side across 12 research dimensions with strict provenance markers.
8. **Research Analytics (`/analytics`)** — `Recharts` bar/line/donut/heatmap & keyword charts + mandatory **Dataset Scope & Limitations Banner**.
9. **Subject Category Explorer (`/explore/categories`)** — Full arXiv taxonomy tree, category descriptions, recent submissions.
10. **Author Explorer (`/explore/authors`)** — Author lookup, timeline, NetworkX co-author graph, disambiguation notice.
11. **Research Recommendations (`/recommendations`)** — Hybrid personalized feed + seed-paper similarity explanations.
12. **Personal Research Library (`/library`)** — Saved papers, favorites, nested project folders/collections, tags, reading statuses, search & reading history.
13. **Literature Review Workspace (`/reviews`)** — Problem definition, editable review matrix, gap synthesis, CSV/XLSX/PDF export.
14. **Citation Generator (`/citations`)** — Single/bulk live preview & download in APA, IEEE, MLA, Harvard, Chicago, BibTeX, RIS with missing-field warnings.
15. **Research Alerts (`/alerts`)** — Manage topic/author/category/keyword subscriptions & notification inbox.
16. **User Dashboard (`/dashboard`)** — Active reading progress, recent searches, library stats, unread alerts, active reviews.
17. **Settings (`/settings`)** — Profile, research interests, pagination/citation defaults, optional AI/LLM toggle.
18. **About Platform (`/about`)** — Native vs. application-derived capability transparency, rate-limit policy, arXiv attribution.

---

## 9. 30-Phase Progressive Development Roadmap (3 Versions · 6 Stages)

Each phase is implemented, verified, and tested before proceeding to the next.

### Version 1.0 — Research Discovery Platform (Phases 01–15)
* **Stage 1 — Research and Foundation**
  * `Phase 01` — Project requirement analysis *(creates `docs/01_project_overview.md` … `docs/09_acceptance_criteria.md`)*
  * `Phase 02` — arXiv API capability and limitation analysis
  * `Phase 03` — System architecture design
  * `Phase 04` — Project initialization and folder structure *(archive legacy `index.html`, scaffold monorepo)*
  * `Phase 05` — Database design and migrations *(PostgreSQL + `pgvector` + Alembic)*
* **Stage 2 — arXiv Integration**
  * `Phase 06` — arXiv API client implementation (`HTTPX`)
  * `Phase 07` — Advanced query builder and XML parsing (`defusedxml` / `Feedparser`)
  * `Phase 08` — API caching, throttling and request queue (Redis 3s global coordinator)
  * `Phase 09` — OAI-PMH metadata synchronization (`arXivRaw` versions, licenses, bulk sync)
  * `Phase 10` — RSS feed integration (`rss.arxiv.org`)
* **Stage 3 — Core Research Discovery**
  * `Phase 11` — Research search engine
  * `Phase 12` — Advanced filtering, sorting and pagination
  * `Phase 13` — Research paper details and version explorer
  * `Phase 14` — Category and author explorer
  * `Phase 15` — Frontend design system and discovery interface (light theme + `shadcn/ui`)

### Version 2.0 — Research Intelligence Platform (Phases 16–20)
* **Stage 4 — Research Intelligence**
  * `Phase 16` — Metadata preprocessing and keyword extraction (`TF-IDF`, `KeyBERT`)
  * `Phase 17` — Embedding generation and semantic search (`Sentence Transformers` + `pgvector`)
  * `Phase 18` — Similar paper recommendation engine (hybrid relevance + cosine + user signals)
  * `Phase 19` — Research topic clustering and potential gap discovery (`BERTopic`/`LDA`, `HDBSCAN`, `NetworkX`)
  * `Phase 20` — Research analytics dashboard (`Pandas`, `NumPy`, `Recharts` + provenance banners)

### Version 3.0 — Complete Academic Research Workspace (Phases 21–30)
* **Stage 5 — Research Workspace**
  * `Phase 21` — User authentication and research profiles
  * `Phase 22` — Personal research library and collections
  * `Phase 23` — Paper reading workspace and document extraction (`PDF.js` + `PyMuPDF`)
  * `Phase 24` — Paper comparison and optional AI research assistance (`Groq` / pluggable LLM)
  * `Phase 25` — Literature review, citation and export engine (7 citation styles + CSV/XLSX/PDF)
* **Stage 6 — Production Readiness**
  * `Phase 26` — Research alerts and notifications (`Celery` + RSS/polled matching)
  * `Phase 27` — Admin dashboard, logging and monitoring (`sync_logs`, `api_request_logs`, `/health*`)
  * `Phase 28` — Security and performance optimization
  * `Phase 29` — Automated, manual and end-to-end testing (`Pytest`, `Vitest`, `Playwright`)
  * `Phase 30` — Production deployment and documentation (`Docker`, Vercel + persistent backend)

---

## 10. Immediate Next Action: Phase 01 Deliverables

When you instruct to start **Phase 01 — Project Requirement Analysis and Technical Discovery**, the following 9 specification documents will be authored and reviewed first (with zero premature application code):

1. `docs/01_project_overview.md`
2. `docs/02_functional_requirements.md`
3. `docs/03_non_functional_requirements.md`
4. `docs/04_arxiv_capability_matrix.md`
5. `docs/05_api_limitations.md`
6. `docs/06_user_workflows.md`
7. `docs/07_project_scope.md`
8. `docs/08_risk_register.md`
9. `docs/09_acceptance_criteria.md`
