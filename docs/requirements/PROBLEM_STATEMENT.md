# Problem Statement — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-02

---

## 1. Background & Core Problem

Students, academic researchers, and technical practitioners rely heavily on **arXiv** as an open-access repository of foundational and emerging preprints across computer science, mathematics, physics, quantitative biology, finance, statistics, electrical engineering, and economics. Despite arXiv's rich programmatic interfaces (Query API, OAI-PMH, and RSS), the everyday literature discovery and review experience remains fragmented and high-friction:

1. **High Query Syntax Barrier:** Effective precision searching on arXiv requires mastering field prefixes (`ti:`, `au:`, `abs:`, `cat:`, `jr:`, `co:`, `rn:`, `id:`), uppercase Boolean operators (`AND`, `OR`, `ANDNOT`), URL-encoded grouping parentheses, and GMT `submittedDate` ranges. Undergraduate and first-time researchers routinely construct overly broad queries and miss relevant literature.
2. **Disconnect Between Discovery and Understanding:** Basic search engines return flat lists of titles and abstracts. Students exploring a new domain (e.g., *"Machine Learning for Logistics Delay Prediction"*) struggle to map related subdomains, recurring methodologies, dominant datasets, key authors, or recent shifts in the topic.
3. **Lack of Structured Comparison & Literature Synthesis Tools:** Preparing a literature review forces students to manually juggle dozens of browser tabs, spreadsheets, PDF readers, and reference managers—re-typing objectives, datasets, algorithms, metrics, limitations, and citation metadata across disconnected tools.
4. **Citation & Metadata Integrity Risks:** General-purpose AI tools often hallucinate non-existent papers, fabricate DOIs or journal references, invent citation counts, or blur preprint status with peer-reviewed publication status.
5. **Unregulated API Scraping & Policy Violations:** Naive client-side tools or multi-threaded scripts violate arXiv's 1-request-per-3-second single-connection policy, trigger HTTP `429`/`503` blocks, fail to handle Atom/OAI-PMH XML safely, or illegally redistribute copyrighted e-prints.

---

## 2. Role-Specific Pain Points

| User Group | Specific Pain Points Addressed |
|---|---|
| **Undergraduate Students** | Overwhelmed by thousands of search results; unsure how to refine broad topics into researchable subtopics; frequent mistakes formatting APA/IEEE/MLA/BibTeX citations; losing track of which papers they actually read. |
| **Postgraduate Students (MS/PhD)** | Need repeatable Boolean query construction, full paper version histories (`v1` vs. `v3`), systematic comparison of datasets/metrics/limitations across 10–30 papers, and exportable literature review matrices (CSV/Excel/PDF). |
| **Researchers & Developers** | Need semantic similarity search beyond exact keyword overlap, author collaboration context, rapid filtering by journal/DOI presence, and daily category/author alerts without manual RSS checking. |
| **Faculty & Advisors** | Need transparent dataset provenance when reviewing trend charts with students, curated project folders, and reliable non-hallucinated summaries/gap hypotheses anchored directly to arXiv source records. |

---

## 3. Strategic Solution Statement

We will build a **modular monolithic Research Discovery & Intelligence Platform** using FastAPI, PostgreSQL (`pgvector`), Redis, Celery, and React/TypeScript (`Tailwind CSS` + `shadcn/ui`) that:

* Routes **all** external research data requests exclusively through a centralized, Redis-throttled arXiv Integration Layer combining **Query API**, **OAI-PMH**, and **RSS**.
* Separates **native arXiv capabilities** from **application-level NLP/ML intelligence** (`Sentence Transformers`, `KeyBERT`, `BERTopic`, `HDBSCAN`, `NetworkX`, `Pandas`) so discovery, semantic matching, analytics, and clustering work reliably **without an LLM**.
* Provides an integrated **Reading, Comparison, Citation, Library, Literature Review, and Alert Workspace** in a distraction-free light academic UI, strictly preserving metadata provenance and paper licensing.
