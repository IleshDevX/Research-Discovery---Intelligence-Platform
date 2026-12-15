# Project Scope — Versioned Delivery Plan (MVP vs. Advanced)

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-07  
> **Strategy:** 3 Progressive Versions · 6 Stages · 30 Phases

---

## 1. Progressive Release Scope

### 1.1 Version 1.0 — MVP: Research Discovery Platform (Phases 01–15)
*Goal: Deliver a rock-solid, policy-compliant arXiv discovery platform with clean light-theme academic UX, zero fabricated metadata, and full native query utilization.*

* **Infrastructure & Gateway (Stages 1–2):**
  * Modular 6-engine repository structure, Docker Compose (PostgreSQL + `pgvector`, Redis, FastAPI, Vite).
  * Centralized `HTTPX` arXiv Query API client, AST `query_builder.py`, `defusedxml`/`Feedparser` Atom parser.
  * Global Redis 3-second single-connection throttle, singleflight deduplication, exponential backoff.
  * OAI-PMH v2.0 integration (`arXivRaw` versions & licenses, incremental metadata sync) + RSS feed ingestion.
* **Core Discovery UI & API (Stage 3):**
  * Pages included: **Home (`/`)**, **Research Search (`/search`)**, **Advanced Search (`/search/advanced`)**, **Paper Details (`/papers/:arxivId`)**, **Subject Category Explorer (`/explore/categories`)**, **Author Explorer (`/explore/authors`)**, and **About Platform (`/about`)**.
  * All 9 searchable fields, Boolean operators, grouping, `submittedDate` ranges, native vs. application filter badges, pagination, authentic version timeline.

### 1.2 Version 2.0 — Research Intelligence Platform (Phases 16–20)
*Goal: Add LLM-free semantic discovery, explainable recommendations, topic clustering, evidence-based gap signals, and interactive analytics.*

* **Intelligence & Analytics (Stage 4):**
  * `TF-IDF` + `KeyBERT` keyword extraction and preprocessing pipeline.
  * `Sentence Transformers` embeddings + `pgvector` semantic search & hybrid result fusion.
  * Explainable Similar Paper Recommendation Engine (`/recommendations` + Paper Details sidebar).
  * `BERTopic`/`LDA` + `HDBSCAN` Topic Explorer (`/explore/topics`) and evidence-based potential research gap signals.
  * `Pandas`/`NumPy` + `NetworkX` + `Recharts` Analytics Dashboard (`/analytics`) with mandatory Dataset Scope & Limitations banners.

### 1.3 Version 3.0 — Complete Academic Research Workspace & Production (Phases 21–30)
*Goal: Complete the full student research lifecycle with personal libraries, reading/comparison tools, literature reviews, citations, alerts, optional AI assistance, and production hardening.*

* **Workspace & Document Intelligence (Stage 5):**
  * Argon2id/JWT Authentication, Profiles & Settings (`/settings`, `/dashboard`).
  * Personal Research Library (`/library`): saved papers, favorites, nested folders/collections, tags, 5 reading statuses, search/reading history.
  * Integrated Reading Workspace (`/workspace/:arxivId`): `PDF.js` viewer, zoom/fullscreen/page jump, notes, highlights, bookmarks, progress, license checks.
  * Ephemeral `PyMuPDF` extraction + 12-dimension Paper Comparison (`/compare`) + **optional** badged AI summarization/simplification/grounded Q&A.
  * Literature Review Workspace (`/reviews`) with CSV/XLSX/PDF export + 7-format Citation Generator (`/citations`) with missing-metadata audit.
* **Production Readiness (Stage 6):**
  * Research Alerts & Notifications (`/alerts`) via Celery + RSS/polling.
  * Admin logging/monitoring (`sync_logs`, `api_request_logs`, `/health`, `/health/ready`).
  * Security audit, performance tuning, comprehensive `Pytest`/`Vitest`/`Playwright` suites, Docker + Vercel/backend deployment.

---

## 2. MVP vs. Advanced Feature Matrix

| Capability | V1.0 (MVP) | V2.0 (Intelligence) | V3.0 (Full Workspace) |
|---|---|---|---|
| Simple & Field-Scoped arXiv Search + Advanced Builder | Included | — | — |
| Native vs. Application Filter Transparency & Pagination | Included | — | — |
| Paper Details + OAI-PMH `v1..vN` Version Explorer | Included | — | — |
| Category Explorer & Basic Author Explorer | Included | Enhanced (`NetworkX` graphs) | — |
| `TF-IDF` / `KeyBERT` Keywords & `pgvector` Semantic Search | — | Included | — |
| Similar Paper Recommendations & Topic Clustering / Gaps | — | Included | Personalized via Library |
| Interactive Research Analytics (`Recharts`) | — | Included | Collection-scoped Analytics |
| User Accounts, Personal Library, Folders, Tags, Statuses | — | — | Included |
| `PDF.js` Reading Workspace + Notes / Highlights / Bookmarks | — | — | Included |
| 12-Dim Paper Comparison + Ephemeral `PyMuPDF` Extraction | — | — | Included |
| Optional AI Summarization / Simplification / Q&A | — | — | Included (Opt-in) |
| Literature Review Matrix + CSV/XLSX/PDF Exports | — | — | Included |
| 7-Format Citation Generator + Alerts + Prod Hardening | — | — | Included |

---

## 3. Explicit Out-of-Scope / Non-Goals

1. **No Non-arXiv Research Databases:** Google Scholar, Semantic Scholar, Crossref, PubMed, IEEE Xplore, OpenAlex, and Scopus are explicitly excluded.
2. **No Fabricated Academic Metrics:** Citation counts, h-index, journal impact factors, and guessed DOIs/affiliations will never be generated.
3. **No Bulk E-Print Redistribution:** The platform will not serve as a public mirror of arXiv PDFs or store full-text PDFs permanently.
4. **No Mandatory LLM Dependency:** Core search, recommendations, clustering, analytics, citations, and alerts must function with zero LLM keys configured.
5. **No Dark Theme Mode:** Per project design governance, only a professional academic light theme is maintained.
6. **No Client-Side arXiv API Calls:** All external arXiv traffic originates strictly from backend services.
