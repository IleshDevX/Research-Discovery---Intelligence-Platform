# Project Overview — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-01  
> **Status:** Approved Baseline for Phase 01

---

## 1. Project Vision

Build a production-grade **Research Discovery & Intelligence Platform** powered exclusively by official **arXiv** services (`Query API`, `OAI-PMH`, and `RSS`) that guides students, researchers, and faculty through the **entire academic research lifecycle**—from initial topic discovery to literature review synthesis and verified reference export—within a clean, accessible, academic light-theme web application.

Unlike simple search wrappers or generative chatbots that invent academic metadata, this platform separates **authentic CC0 arXiv metadata** from **transparent, reproducible application-level intelligence** (`TF-IDF`, `KeyBERT`, `Sentence Transformers`, `pgvector`, `BERTopic`, `NetworkX`, `Pandas`), while keeping generative LLMs strictly optional and source-grounded.

---

## 2. Core Objectives

1. **Maximize Official arXiv Capabilities:** Utilize the arXiv Query API (`export.arxiv.org/api/query`), OAI-PMH v2.0 (`oaipmh.arxiv.org/oai`), and RSS/Atom feeds (`rss.arxiv.org`) through a centralized, policy-compliant backend integration layer.
2. **Support the Complete Student Research Lifecycle:** Connect discovery, filtering, exploration, reading, comparison, trend analytics, gap investigation, organization, citation formatting, and literature review preparation in one cohesive workspace.
3. **Deliver LLM-Independent Core Intelligence:** Ensure keyword search, semantic search, hybrid recommendations, keyword extraction, topic clustering, collaboration graphs, and trend analytics operate reliably without requiring an external LLM or paid API key.
4. **Guarantee Academic Integrity & Provenance:** Never fabricate research papers, authors, DOIs, journal references, or citation counts. Clearly label native arXiv capabilities vs. application-derived analytics vs. optional AI outputs.
5. **Respect Licensing & API Governance:** Enforce global 1-request-per-3-second arXiv rate limiting, single-connection discipline, XML parsing security, and per-paper e-print copyright/licensing rules.

---

## 3. Target Audience & Persona Requirements

| Persona | Primary Goals | Key Platform Needs |
|---|---|---|
| **Undergraduate Students** | Find foundational and recent papers for term papers, capstones, and thesis proposals without knowing complex query syntax. | Simple topic search, guided Query Builder, Topic Explorer for subdomains/keywords, plain-language paper details, single-click APA/IEEE/BibTeX citations, Reading Status tracking. |
| **Postgraduate Students (MS / PhD)** | Conduct rigorous, exhaustive literature reviews; compare methodologies, datasets, and metrics; identify evidence-based research gaps; stay current in a subfield. | Boolean grouping (`AND`/`OR`/`ANDNOT`), version history (`v1..vN`), 12-dimension Paper Comparison matrix, Literature Review Workspace with CSV/XLSX/PDF export, daily RSS/polled research alerts. |
| **Researchers & Engineers** | Track state-of-the-art preprints, algorithms, and benchmarks; discover semantically related papers; inspect author ecosystems. | Semantic search (`Sentence Transformers` + `pgvector`), hybrid recommendations, Author Explorer with co-author networks, Analytics trend & keyword velocity charts, BibTeX/RIS bulk export. |
| **Faculty & Academic Advisors** | Curate reading collections for labs/courses, monitor emerging research areas across arXiv categories, guide students toward under-explored intersections. | Nested project collections, Topic clustering & emerging-topic analytics, shareable/exportable literature matrices, explicit dataset provenance & sample boundaries. |

---

## 4. The Complete Student Research Lifecycle

```text
[1. Topic Identification] ──▶ [2. Paper Discovery] ──▶ [3. Filtering & Recommendations]
         ▲                                                          │
         │                                                          ▼
[8. Continuous Monitoring] ◀── [7. Organize, Cite & Review] ◀── [4. Reading & Understanding]
                                         ▲                          │
                                         │                          ▼
                               [6. Potential Gap Inquiry] ◀── [5. Comparison & Trend Analysis]
```

1. **Topic Identification:** Enter a broad interest (e.g., *"Artificial Intelligence in Healthcare"*) in the Topic Explorer to uncover subdomains, frequent keywords, active categories, and recent papers.
2. **Paper Discovery:** Query arXiv natively via simple search, field-scoped queries (`ti`, `au`, `abs`, `cat`, `jr`, `co`, `rn`, `id`, `all`), or the Visual Boolean Query Builder.
3. **Filtering & Recommendations:** Narrow by native submission dates and sort orders, apply transparent dataset filters (`has_doi`, `has_journal_ref`), and surface hybrid semantic + metadata recommendations.
4. **Reading & Understanding:** Inspect full metadata and `v1..vN` versions on Paper Details, read via the integrated `PDF.js` Reading Workspace, and capture notes, highlights, bookmarks, and reading progress.
5. **Comparison & Trend Analysis:** Compare 2–5 papers across 12 structured research dimensions and inspect publication trends, category distributions, author activity, and keyword frequencies on the Analytics Dashboard.
6. **Potential Gap Investigation:** Inspect cluster density, methodology/dataset coverage, and evidence-based gap hypotheses grounded strictly in retrieved abstracts/papers.
7. **Organization, Citation & Literature Review:** Organize into nested project folders with reading statuses (`To Read`, `Currently Reading`, `Completed`, `Important`, `Under Review`), build a Literature Review Matrix, validate citations across 7 formats, and export to CSV, Excel, or PDF.
8. **Continuous Monitoring:** Subscribe to topics, authors, categories, or keywords via daily arXiv RSS feeds and compliant background polling.

---

## 5. Planned Website Pages (18 Pages) & Six-Engine Architecture

### 5.1 Six Modular Monolithic Backend Engines

| Engine | Responsibility |
|---|---|
| **Engine 1 — Research Discovery Engine** | Keyword search, Advanced Query Builder, native/app filtering, pagination, Category Explorer, Author Explorer, Paper Details & Version Explorer, Search History. |
| **Engine 2 — Research Intelligence Engine** | Text preprocessing, `TF-IDF`/`KeyBERT` keyword extraction, `Sentence Transformers` + `pgvector` semantic search, hybrid recommendations, `BERTopic`/`LDA` + `HDBSCAN` clustering, evidence-based gap suggestions. |
| **Engine 3 — Research Analytics Engine** | `Pandas`/`NumPy` submission trends, YoY growth, category distribution, `NetworkX` co-author & keyword graphs, emerging topic detection, explicit dataset provenance metadata. |
| **Engine 4 — Document Intelligence Engine** | `PDF.js` workspace delivery, license verification, ephemeral `PyMuPDF` text extraction, 12-dimension Paper Comparison, optional LLM summarization/simplification/grounded Q&A. |
| **Engine 5 — Research Workspace Engine** | User accounts & profiles, Personal Library (collections, folders, tags, reading statuses), notes/highlights/bookmarks, Literature Review Matrix, 7-format Citation Engine, CSV/XLSX/PDF exports. |
| **Engine 6 — Research Monitoring Engine** | Subscriptions (topic, author, category, keyword), Celery RSS & polling workers, notification inbox, `sync_logs`, `api_request_logs`, health & readiness monitoring. |

### 5.2 Complete 18-Page Frontend Map

| # | Page | Route | Primary Engine(s) | Target Version |
|---|---|---|---|---|
| 1 | **Home** | `/` | Discovery, Intelligence | V1.0 |
| 2 | **Research Search** | `/search` | Discovery | V1.0 |
| 3 | **Advanced Search** | `/search/advanced` | Discovery | V1.0 |
| 4 | **Research Topic Explorer** | `/explore/topics` | Discovery, Intelligence | V2.0 |
| 5 | **Research Paper Details** | `/papers/:arxivId` | Discovery, Workspace | V1.0 |
| 6 | **Research Reading Workspace** | `/workspace/:arxivId` | Document, Workspace | V3.0 |
| 7 | **Paper Comparison** | `/compare` | Document, Intelligence | V3.0 |
| 8 | **Research Analytics** | `/analytics` | Analytics | V2.0 |
| 9 | **Subject Category Explorer** | `/explore/categories` | Discovery | V1.0 |
| 10 | **Author Explorer** | `/explore/authors` | Discovery, Analytics | V1.0 (enh. V2.0) |
| 11 | **Research Recommendations** | `/recommendations` | Intelligence | V2.0 |
| 12 | **Personal Research Library** | `/library` | Workspace | V3.0 |
| 13 | **Literature Review Workspace** | `/reviews` | Workspace | V3.0 |
| 14 | **Citation Generator** | `/citations` | Workspace | V3.0 |
| 15 | **Research Alerts** | `/alerts` | Monitoring | V3.0 |
| 16 | **User Dashboard** | `/dashboard` | Workspace, Monitoring | V3.0 |
| 17 | **Settings** | `/settings` | Workspace | V3.0 |
| 18 | **About Platform** | `/about` | Discovery, Monitoring | V1.0 |

---

## 6. Measurable Final Product Success Criteria

1. **100% Source Compliance:** Zero non-arXiv external paper data sources; 100% of outbound arXiv HTTP calls routed through the centralized rate-limited backend gateway ($\ge 3.0\text{s}$ inter-request spacing, single active connection).
2. **Zero Fabrication Rate:** 0% fabricated papers, authors, DOIs, journal names, or citation counts across API responses, UI views, citations, and exports.
3. **LLM-Free Core Continuity:** 100% of discovery, semantic search, clustering, analytics, library, citation, and alert features pass E2E tests with external LLM keys disabled/unset.
4. **Complete Workflow Coverage:** All 18 frontend pages, 6 backend engines, and 7 citation formats operational with real PostgreSQL/Redis/arXiv backing—zero dead buttons or placeholder mocks in production builds.
5. **Performance & Reliability:** Cached search queries respond in $< 500\text{ ms}$ (p95); local `pgvector` semantic queries respond in $< 800\text{ ms}$ (p95); graceful degradation returns cached results or actionable errors when upstream arXiv is unavailable.
6. **Quality Gates:** $\ge 85\%$ backend unit/integration coverage on core parsers, query builders, formatters, and rate limiters; 100% pass rate on critical Playwright E2E lifecycle flows; WCAG 2.1 AA contrast and keyboard accessibility on the light academic theme.
