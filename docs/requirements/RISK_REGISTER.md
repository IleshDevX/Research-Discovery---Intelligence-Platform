# Risk Register, Assumptions, Dependencies & Limitations

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-09

---

## 1. Technical & Operational Risk Register

| ID | Risk Description | Likelihood | Impact | Mitigation Strategy | Owner Phase |
|---|---|---|---|---|---|
| **RISK-01** | **arXiv IP Rate Ban / HTTP 429–503** due to burst traffic or parallel web/Celery workers violating the 3s single-connection limit. | High | Critical | Centralize all egress behind a Redis distributed 3s rate-limiter/queue + singleflight coalescing + exponential backoff with `Retry-After` handling. | Phase 06, 08 |
| **RISK-02** | **XML Bomb / XXE Vulnerability** from malformed or maliciously crafted XML feeds. | Low | Critical | Parse all Atom, OAI-PMH, and RSS XML strictly via `defusedxml` with DTDs/external entities disabled. | Phase 07, 28 |
| **RISK-03** | **PDF Copyright / Redistribution Violation** if backend caches/exposes raw PDFs publicly or bypasses restrictive licenses. | Medium | High | Store metadata only; inspect OAI-PMH `<license>` URIs; enforce authenticated `no-store` ephemeral streams and fall back to canonical `arxiv.org/pdf/<id>` links. | Phase 09, 23 |
| **RISK-04** | **Slow Live Queries & Cold Cache Latency** (>3s wait when multiple uncached users search simultaneously). | High | Medium | Warm local PostgreSQL index via OAI-PMH incremental syncs; cache frequent queries/categories in Redis; surface transparent queue/loading skeletons. | Phase 08, 09 |
| **RISK-05** | **Author Name Homonym Ambiguity** (e.g., `"J. Wang"` merging distinct researchers in Author Explorer). | High | Medium | Display explicit disambiguation caveats in `/explore/authors`, allow co-author/category narrowing, and avoid claiming verified author identities. | Phase 14 |
| **RISK-06** | **Misleading Research Gap Claims** (students treating sparse arXiv clusters as definitive proof no prior art exists globally). | Medium | High | Frame outputs strictly as *"Potential Gap Signals (Analyzed arXiv Sample)"*, cite supporting `arxiv_id`s, and note arXiv-only coverage. | Phase 19 |
| **RISK-07** | **30,000-Result API Pagination Ceiling & Approximate `totalResults`** causing broken pagination or skewed analytics. | Medium | Medium | Clamp UI pagination safely below 30k, display dataset sample bounds on `/analytics`, and use OAI-PMH for bulk historical analytics. | Phase 12, 20 |
| **RISK-08** | **PDF Text Extraction Noise** (multi-column LaTeX layouts, equations, tables parsed poorly by `PyMuPDF`). | High | Medium | Use layout-aware block sorting in `PyMuPDF`, treat extracted comparison fields as draft aids with page provenance, and allow user editing in Literature Review Matrix. | Phase 23, 24 |
| **RISK-09** | **AI Hallucination in Optional LLM Layer** (inventing claims or citations during summarization/Q&A). | Medium | High | Enforce strict retrieval-augmented prompting over extracted chunks, require inline citations, and attach `"AI-Generated — Verify Against Source"` badges. | Phase 24 |
| **RISK-10** | **Local ML Memory Footprint** (`Sentence Transformers` + `BERTopic`/`HDBSCAN` consuming excessive RAM in backend container). | Medium | Medium | Run compact embeddings (`all-MiniLM-L6-v2`, 384d), isolate heavy batch jobs in Celery workers, and support lazy model loading. | Phase 17, 19 |

---

## 2. Project Assumptions

* **ASM-01:** Official arXiv endpoints (`export.arxiv.org`, `oaipmh.arxiv.org`, `rss.arxiv.org`) remain publicly accessible under arXiv's documented Terms of Use.
* **ASM-02:** PostgreSQL with `pgvector`, Redis, Python 3.11+, and Node.js 20+ are available in local Docker and production backend environments.
* **ASM-03:** Students and researchers accept arXiv-only coverage (preprints + author-reported DOIs/`journal_ref`s) when clearly disclosed.
* **ASM-04:** Public/unauthenticated visitors can use discovery/analytics/citation tools, while authenticated accounts are required for persistent libraries, notes, literature reviews, and alerts.

---

## 3. Dependencies

* **DEP-01 (External):** arXiv Query API, OAI-PMH v2.0, and RSS daily feeds (updated Mon–Fri ~midnight EST).
* **DEP-02 (Infrastructure):** PostgreSQL + `pgvector` extension, Redis broker/cache, Celery worker runtime.
* **DEP-03 (Backend Libraries):** `fastapi`, `httpx`, `defusedxml`, `feedparser`, `sqlalchemy`, `alembic`, `pandas`, `scikit-learn`, `sentence-transformers`, `keybert`, `bertopic`, `hdbscan`, `networkx`, `pymupdf`, `openpyxl`, `reportlab`/`weasyprint`.
* **DEP-04 (Frontend Libraries):** `react`, `typescript`, `vite`, `tailwindcss`, `shadcn/ui`, `pdfjs-dist`, `recharts`.
* **DEP-05 (Optional):** External/local LLM provider key (`Groq` or OpenAI-compatible) only when optional AI layer is enabled.

---

## 4. Known Project & arXiv Limitations

* **LIM-01 (arXiv-Only Domain Coverage):** Excludes non-arXiv biomedical, humanities, or closed-access journals not deposited on arXiv.
* **LIM-02 (No Native Citation Graph / Counts):** arXiv APIs do not provide citation counts, forward citations, or impact factors.
* **LIM-03 (Partial Affiliations & Publication Links):** `arxiv:affiliation`, `doi`, and `journal_ref` appear only when voluntarily supplied by authors.
* **LIM-04 (No `lastUpdatedDate:` Query Filter):** Search API supports `lastUpdatedDate` only for sorting, requiring dataset-level or OAI-PMH datestamp filtering.
* **LIM-05 (Weekend/Holiday RSS Silence):** arXiv RSS announcement feeds emit zero new entries on weekends and arXiv holidays; alert workers must handle empty feeds gracefully.
