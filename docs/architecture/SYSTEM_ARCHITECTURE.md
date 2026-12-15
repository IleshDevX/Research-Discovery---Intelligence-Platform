# System Architecture — Research Discovery & Intelligence Platform

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-01  
> **Architectural Style:** Modular Monolith (Six Independent Functional Engines + Centralized arXiv Gateway)

---

## 1. Architectural Philosophy & Design Invariants

1. **Modular Monolith Over Premature Microservices:** All six functional engines run inside a cohesive FastAPI backend codebase with strict package, repository, and data-ownership boundaries—enabling atomic PostgreSQL transactions, shared Redis coordination, and straightforward future extraction if any engine scales independently.
2. **Single-Egress arXiv Integration Gateway:** All outbound HTTP requests to `export.arxiv.org`, `oaipmh.arxiv.org`, and `rss.arxiv.org` from both FastAPI request handlers and Celery workers **must** pass through `app/integrations/arxiv/`. Direct `arxiv.org` requests from engine logic or the React frontend are strictly prohibited.
3. **Zero-LLM Core Continuity:** Discovery, semantic search (`Sentence Transformers` + `pgvector`), keyword extraction (`KeyBERT`/`TF-IDF`), clustering (`BERTopic`/`HDBSCAN`), graph analytics (`NetworkX`), citations, and alerts operate fully without external LLM APIs.
4. **Strict Data Provenance:** Every persisted record and API payload separates CC0 arXiv metadata, deterministic NLP/analytics outputs, user workspace artifacts, and optional AI-generated content.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    Browser["Academic Light-Theme SPA\n(React + TypeScript + Vite + Tailwind + shadcn/ui)"]
    
    subgraph BackendHost["Backend Application Tier"]
        API["FastAPI REST Gateway\n(Auth · Pydantic v2 · IP/User Rate Limits · CORS · OpenAPI)"]
        
        subgraph Engines["Six Independent Functional Engines"]
            E1["Engine 1: Discovery\nSearch, Filters, Versions, Categories, Authors"]
            E2["Engine 2: Intelligence\nSemantic Search, Keywords, Recommendations, Topics, Gaps"]
            E3["Engine 3: Analytics\nTrends, Distributions, NetworkX Graphs"]
            E4["Engine 4: Document Intelligence\nPDF Stream, PyMuPDF Extract, Compare, Opt. AI"]
            E5["Engine 5: Research Workspace\nAuth, Library, Notes, Lit Reviews, Citations, Exports"]
            E6["Engine 6: Research Monitoring\nSubscriptions, Alerts, Sync & API Logs, Health"]
        end

        subgraph Gateway["Centralized arXiv Integration Gateway"]
            QB["Query Builder & Validator"]
            RL["Global 3s Redis Throttle + Singleflight"]
            HTTP["HTTPX Async Client + Retry/Circuit Breaker"]
            Parse["defusedxml / Feedparser + Canonical Normalizer"]
        end

        Celery["Celery Workers & Beat\n(OAI-PMH Harvest · RSS Alerts · Embeddings · Exports)"]
    end

    subgraph DataTier["Persistence & Cache Tier"]
        PG[("PostgreSQL + pgvector\nMetadata, Vectors, Workspace, Audit Logs")]
        Redis[("Redis\nResponse Cache · Throttle Lock · Singleflight · Broker")]
    end

    subgraph External["External Services"]
        ArXiv["Official arXiv Services\nexport.arxiv.org · oaipmh.arxiv.org · rss.arxiv.org"]
        LLM["Optional Pluggable LLM\n(Groq / OpenAI-Compatible — Opt-In Only)"]
    end

    Browser -->|"HTTPS REST JSON"| API
    API --> E1 & E2 & E3 & E4 & E5 & E6
    E1 & E2 & E3 & E4 & E5 & E6 --> PG
    E1 & E2 & E3 & E4 & E6 --> Redis
    E1 & E6 --> QB --> HTTP
    E4 -.->|"Opt-in Ephemeral Prompt"| LLM
    Celery --> E2 & E5 & E6
    Celery --> HTTP
    HTTP --> RL --> ArXiv
    ArXiv --> Parse --> PG
    Parse --> Redis
```

---

## 3. Layer Responsibilities

| Architectural Layer | Technology | Core Responsibilities |
|---|---|---|
| **Presentation Tier** | React 18, TypeScript, Vite, Tailwind, `shadcn/ui`, `Recharts`, `PDF.js` | 18 academic light-theme pages, TanStack Query server state, Zustand UI/workspace state, zero secrets, zero direct arXiv calls. |
| **API Gateway Tier** | FastAPI, Pydantic v2, Uvicorn/Gunicorn | Route registration (`/api/v1/*`, `/health*`), JWT/cookie auth dependency injection, request validation, unified error envelope, correlation IDs. |
| **Engine Tier** | 6 Python packages (`app/engines/*`) | Domain business logic, hybrid search fusion, analytics aggregation, citation formatting, export streaming, alert matching. |
| **Integration Gateway** | `app/integrations/arxiv/*` (`HTTPX`, `defusedxml`, `Feedparser`) | Safe AST query compilation, canonical `arxiv_id` keying, global 3s Redis throttling, singleflight deduplication, OAI-PMH (`>=60s` timeout) & RSS clients. |
| **Background Tier** | Celery + Celery Beat | Nightly/scheduled OAI-PMH incremental syncs, daily Mon–Fri RSS feed polling, batch `Sentence Transformers` embedding & `BERTopic` clustering, heavy PDF/XLSX exports. |
| **Database Tier** | PostgreSQL 16 + `pgvector` + SQLAlchemy + Alembic | ACID storage for CC0 metadata, `VECTOR(384)` embeddings, user libraries, annotations, literature reviews, sync/API audit logs. |
| **Cache & Broker Tier** | Redis 7 | Query/paper TTL caching, distributed 3-second arXiv mutex/timestamp key, singleflight locks, circuit-breaker counters, Celery broker/results. |

---

## 4. Core Architectural Mitigations from Phase 02 Findings

1. **OAI-PMH Latency Isolation (`DEC-009` / `KI-006`):** Because `oaipmh.arxiv.org` `GetRecord` (`arXivRaw`) measured `20.02s`, `oai_client.py` uses a `>= 60s` read timeout, never runs synchronously inside search list endpoints, and caches `paper_versions` and `license_uri` in PostgreSQL on first detail view or Celery harvest.
2. **Canonical `id_list` Re-Indexing (`DEC-010` / `KI-007`):** Because `id_list` responses do not guarantee preservation of input order, `normalizer.py` maps parsed entries into a dictionary keyed by normalized base `arxiv_id` and reconstructs caller order deterministically.
3. **Cross-Listed Category Transparency:** Because `cat:cs.AI` matches both primary and secondary `<category>` tags, search DTOs return both `primary_category` and `categories[]` and label UI filters accurately.
4. **Rollover Empty RSS Resilience (`KI-005`):** `rss_client.py` treats `HTTP 200` feeds with 0 entries as normal empty announcement windows.
