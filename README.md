# Research Discovery & Intelligence Platform (arXiv API)

A production-grade, modular academic research discovery, analytics, and literature review platform powered exclusively by official **arXiv** services (`Query API`, `OAI-PMH v2.0`, and `RSS`), designed to guide students and researchers through the entire research lifecycle—from topic discovery to verified reference export—without requiring an external LLM.

---

## Core Capabilities

* **Research Discovery Engine:** Keyword, field-scoped (`ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all`), Boolean (`AND`/`OR`/`ANDNOT`), Visual Query Builder, native vs. dataset filtering, authentic `v1..vN` version explorer, Category & Author explorers.
* **Research Intelligence Engine (LLM-Free Core):** `TF-IDF`/`KeyBERT` keyword extraction, `Sentence Transformers` + `pgvector` semantic search, hybrid recommendations, `BERTopic`/`HDBSCAN` topic clustering, and evidence-based potential research gap signals.
* **Research Analytics Engine:** `Pandas`/`NumPy` trends, category & author activity, `NetworkX` co-occurrence graphs, and `Recharts` dashboards with mandatory dataset provenance banners.
* **Document Intelligence Engine:** License-aware `PDF.js` reading workspace, ephemeral `PyMuPDF` extraction, 12-dimension side-by-side paper comparison, and optional badged AI summarization/Q&A.
* **Research Workspace Engine:** Personal library, nested project folders, tags, reading statuses, notes/highlights/bookmarks, Literature Review Matrix with CSV/XLSX/PDF export, and 7-format citation generator (APA, IEEE, MLA, Harvard, Chicago, BibTeX, RIS).
* **Research Monitoring Engine:** Daily `rss.arxiv.org` + throttled polling research alerts, notifications, sync logs, and operational health checks.

---

## Architecture & Tech Stack

* **Frontend:** React, TypeScript, Vite, Tailwind CSS, `shadcn/ui`, `PDF.js`, `Recharts` (Clean Light Academic Theme)
* **Backend:** Python, FastAPI, `HTTPX`, `defusedxml`, `Feedparser`, `PyMuPDF`
* **Data & ML:** PostgreSQL + `pgvector`, SQLAlchemy, Alembic, Redis, Celery, `Pandas`, `Scikit-learn`, `Sentence Transformers`, `KeyBERT`, `BERTopic`, `HDBSCAN`, `NetworkX`
* **Testing & Infra:** `Pytest`, `Vitest`, `Playwright`, Docker

---

## Project Status

* **Current Phase:** Phase 01 — Project Requirement Analysis (**COMPLETE**)
* **Roadmap:** 3 Versions (V1.0 Discovery · V2.0 Intelligence · V3.0 Workspace) across 6 Stages / 30 Phases. See [docs/PROJECT_PROGRESS.md](docs/PROJECT_PROGRESS.md).

---

## Documentation Index

* Master Rules & Execution Protocol: [AGENTS.md](AGENTS.md)
* Master Technical Blueprint: [Technical Blueprint.md](Technical%20Blueprint.md)
* Architecture Overview: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
* Decision Log: [docs/DECISION_LOG.md](docs/DECISION_LOG.md)
* Known Issues: [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md)
* Requirements Suite: `docs/requirements/`
* Phase Reports: `docs/phase_reports/`

---

## arXiv Interoperability Attribution

> *Thank you to arXiv for use of its open access interoperability.*  
> All descriptive paper metadata is sourced from official arXiv APIs under arXiv Terms of Use. E-print PDFs remain subject to their respective author/arXiv licenses and are never bulk-redistributed by this platform.
