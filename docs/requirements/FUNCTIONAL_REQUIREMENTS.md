# Functional Requirements — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-03  
> **Architecture Alignment:** 6 Modular Engines + Centralized arXiv Integration Layer

---

## 1. Engine 1 — Research Discovery Engine (`ENG-DISC`)

### 1.1 Research Paper Search Engine
* **FR-101 (Simple & Topic Search):** Users shall enter a natural research topic or keywords (e.g., *"Machine Learning for Logistics Delay Prediction"*) and retrieve matching arXiv papers via backend-compiled `search_query` calls.
* **FR-102 (Field-Scoped Search):** The search engine shall support all 9 documented arXiv fields: `ti` (title), `au` (author), `abs` (abstract), `co` (comments), `jr` (journal reference), `cat` (subject category), `rn` (report number), `id` (arXiv identifier), and `all` (all fields).
* **FR-103 (Phrase, Multi-Keyword & Boolean Operators):** Users shall be able to run exact phrase queries (`"..."`), multi-term queries, and Boolean expressions using `AND`, `OR`, and `ANDNOT` with nested grouping parentheses.
* **FR-104 (ID & Version Lookup):** Users shall be able to fetch one or multiple specific papers via `id_list` (legacy IDs like `hep-th/9901001`, modern IDs like `2303.08774`, and versioned IDs like `2303.08774v1`).
* **FR-105 (Advanced Query Builder & Raw Preview):** The `/search/advanced` page shall provide a visual form builder (primary topic, related keywords, exclusions, category, sort, date range) that live-compiles the exact arXiv `search_query` string, lets users copy the backend/API query syntax, and executes a **"Test arXiv Query"** via the controlled backend proxy (respecting the 3s throttle).
* **FR-106 (Recent Papers Discovery):** Users shall be able to browse recently announced submissions across categories via arXiv RSS feeds and `submittedDate`/`lastUpdatedDate` descending queries.
* **FR-107 (Search History):** Authenticated users shall have their executed queries, filters, and timestamps recorded in `search_history` and reloadable in one click.

### 1.2 Advanced Filtering, Sorting & Pagination
* **FR-108 (Native vs. Application Filter Distinction):** Every filter control in the UI and API response shall explicitly display whether it is a **Native arXiv Filter** (executed upstream) or an **Application Filter** (applied over retrieved/indexed dataset).
* **FR-109 (Native Sorting):** Users shall sort results by `relevance`, `submittedDate` (newest/oldest), and `lastUpdatedDate` in `ascending` or `descending` order.
* **FR-110 (Native Date-Range Filtering):** Users shall filter by submission date range and publication year range mapped to arXiv's `submittedDate:[YYYYMMDDHHMM TO YYYYMMDDHHMM]` GMT syntax.
* **FR-111 (Application-Level Filtering):** Users shall filter retrieved/cached results by `lastUpdatedDate` window, presence of `DOI` (`has_doi`), presence of `journal_ref` (`has_journal_ref`), research domain, and exact author match—showing both `native_total_results` and `filtered_count`.
* **FR-112 (Pagination):** Users shall configure results per page (10, 25, 50, 100), navigate pages via `start` and `max_results`, and receive clear boundary messaging near arXiv's 30,000-offset / 2,000-per-request limits.

### 1.3 Research Paper Details & Version Explorer
* **FR-113 (Complete Metadata Display):** `/papers/:arxivId` shall render title, arXiv ID, authors, author affiliations (only when provided in Atom XML), full abstract, primary category, additional categories, initial submission date, last updated date, current version identifier, DOI (when available), journal reference (when available), author comments, canonical arXiv abstract URL, and canonical PDF URL.
* **FR-114 (Non-Fabrication Rule):** Absent optional fields (`doi`, `journal_ref`, `affiliation`, `comments`, `report_no`) shall explicitly display `"Not provided in arXiv metadata"` and never be guessed or synthesized.
* **FR-115 (Authentic Version Explorer):** The Paper Details page and `/api/v1/papers/{id}/versions` shall retrieve and display available article versions (`v1..vN`) and per-paper license URIs using OAI-PMH (`metadataPrefix=arXivRaw`).

### 1.4 Category & Author Explorers
* **FR-116 (Subject Category Explorer):** `/explore/categories` shall present arXiv's complete hierarchical taxonomy (`cs`, `math`, `physics`, `q-bio`, `q-fin`, `stat`, `eess`, `econ` and subcategories) with official descriptions, recent paper previews, and one-click search launch.
* **FR-117 (Author Explorer):** `/explore/authors` shall search by author name (`au:`), display matching papers, publication year timeline, primary categories, and frequent co-authors within the retrieved set, accompanied by an explicit notice that arXiv lacks persistent author IDs (homonym disambiguation caveat).

---

## 2. Engine 2 — Research Intelligence Engine (`ENG-INTEL`)

*All core Engine 2 capabilities shall execute locally without requiring an external LLM.*

* **FR-201 (Metadata Preprocessing & Keyword Extraction):** The backend shall extract top representative keywords and keyphrases from paper titles and abstracts using `TF-IDF` and `KeyBERT`, storing provenance (`paper_keywords`).
* **FR-202 (Semantic Search):** The platform shall generate vector embeddings using `Sentence Transformers` and index them in PostgreSQL `pgvector` (`paper_embeddings`) to support semantic similarity retrieval.
* **FR-203 (Hybrid Result Fusion):** Search and Recommendations shall support hybrid ranking combining keyword relevance (`arXiv`/`BM25`), `pgvector` cosine similarity, and optional user library/interest signals.
* **FR-204 (Similar Paper Recommendations):** `/recommendations` and `/papers/:arxivId` shall recommend related papers based on abstract embedding similarity, shared keywords, shared categories, common authors, saved papers, and user research interests, displaying explainable match reasons (e.g., *"82% abstract similarity · Shared cs.LG, cs.AI"*).
* **FR-205 (Research Topic Explorer & Clustering):** `/explore/topics` shall accept a broad topic, retrieve/index a bounded paper corpus, and apply `BERTopic`/`LDA` and `HDBSCAN`/`K-Means` to surface related topics, research subdomains, frequent keywords, emerging areas, and recent developments.
* **FR-206 (Evidence-Based Potential Research Gap Suggestions):** `/api/v1/topics/gaps` and Topic Explorer shall identify sparse cross-cluster intersections, underrepresented methodology-dataset pairings, and limitation patterns from retrieved papers—explicitly presented as **evidence-based hypotheses grounded in the analyzed arXiv sample**, never as definitive proof that no research exists.
* **FR-207 (Optional AI Query Expansion & Topic Suggestions):** When the user enables optional AI integration, `/api/v1/ai/*` may suggest expanded synonyms or related subtopics, clearly badged as AI-generated.

---

## 3. Engine 3 — Research Analytics Engine (`ENG-ANLY`)

* **FR-301 (Temporal Publication Trends):** `/analytics` shall compute paper counts by year, submission trends over time, and year-over-year (YoY) growth rates using `Pandas`/`NumPy`.
* **FR-302 (Category & Topic Distribution):** Display interactive `Recharts` bar, donut, and stacked area charts for category distribution and topic-wise paper distribution.
* **FR-303 (Keyword & Author Activity):** Display frequently occurring keywords, emerging keyword velocity, and most active authors within the retrieved/indexed dataset.
* **FR-304 (Relationship Networks):** Compute keyword co-occurrence matrices/heatmaps and author/topic relationship graphs via `NetworkX`.
* **FR-305 (Mandatory Provenance & Sampling Disclosure):** Every analytics visualization and API response (`/api/v1/analytics/*`) shall include a visible disclosure banner specifying the exact query, dataset source (`arXiv Query API` / `OAI-PMH`), sample size ($N$), time range covered, and sampling limitations.

---

## 4. Engine 4 — Document Intelligence Engine (`ENG-DOC`)

* **FR-401 (Integrated Reading Workspace):** `/workspace/:arxivId` shall provide an interactive `PDF.js` reader with fullscreen mode, zoom controls, page navigation, persistent reading progress (`last_page`, `progress_pct`), and direct links to the canonical arXiv abstract and PDF pages.
* **FR-402 (License-Aware PDF Handling):** Before proxying/streaming or extracting text from a paper PDF, the backend shall check `license_uri` metadata and arXiv ToS rules; restricted papers shall fall back to direct canonical `arxiv.org/pdf/<id>` links without server-side redistribution.
* **FR-403 (Ephemeral Content Extraction):** When users request deep comparison or Q&A on permitted papers, `PyMuPDF` shall extract structured text ephemerally in memory with page references without permanently mirroring full-text PDFs.
* **FR-404 (12-Dimension Paper Comparison):** `/compare` shall let users select 2–5 papers and compare them side by side on: (1) Research Objectives, (2) Authors, (3) Submission Dates, (4) Categories, (5) Abstracts, (6) Methodologies, (7) Datasets, (8) Algorithms, (9) Evaluation Metrics, (10) Research Findings, (11) Limitations, and (12) Future Research Scope. Fields not present in arXiv metadata or unextracted from accessible PDFs shall be explicitly labeled `"Unavailable in arXiv metadata / Not extracted"`. Comparison snapshots can be saved (`saved_comparisons`).
* **FR-405 (Optional AI Summarization, Simplification & Grounded Q&A):** When enabled, users can request plain-language abstract simplification, structured paper summarization, methodology extraction, or Q&A over accessible content. Outputs must cite exact paper IDs/sections/page numbers and carry an `"AI-Generated"` badge.

---

## 5. Engine 5 — Research Workspace Engine (`ENG-WORK`)

* **FR-501 (Authentication & Researcher Profiles):** Users shall register, log in, refresh sessions, log out, and manage profile settings (`/settings`: affiliation, research interests, default page size, default citation format, AI opt-in toggle).
* **FR-502 (Personal Research Library):** `/library` shall support saving papers, marking favorites, assigning custom tags, organizing into nested project folders/collections (`collections`, `research_projects`), and setting reading status (`To Read`, `Currently Reading`, `Completed`, `Important`, `Under Review`).
* **FR-503 (Notes, Highlights, Bookmarks & History):** Inside the Reading Workspace and Library, users shall create/edit/delete personal notes, PDF coordinate highlights, and page bookmarks, and inspect their reading and search history.
* **FR-504 (Literature Review Workspace):** `/reviews` shall let users define a research problem and research questions, attach saved papers, populate and edit a structured Literature Review Matrix (objectives, methodology, datasets, algorithms, metrics, findings, limitations, research gaps), and synthesize findings.
* **FR-505 (Literature Review Export):** Users shall export literature review matrices and saved paper sets to **CSV**, **Excel (`.xlsx`)**, and **PDF** via `/api/v1/exports`.
* **FR-506 (Citation & Reference Management):** `/citations` and Paper Details shall generate deterministic citations in **APA**, **IEEE**, **MLA**, **Harvard**, **Chicago**, **BibTeX**, and **RIS** with live preview, one-click copy, single/bulk export (`.bib`/`.ris`/`.txt`), reference list assembly, and explicit **missing-metadata warnings** (e.g., *"DOI and Journal Reference not reported on arXiv"*).
* **FR-507 (User Dashboard):** `/dashboard` shall summarize currently reading papers, reading status counts, recent searches, active literature reviews, and unread alerts.

---

## 6. Engine 6 — Research Monitoring Engine (`ENG-MON`)

* **FR-601 (Discovery Subscriptions):** `/alerts` shall allow authenticated users to follow specific research topics, authors, subject categories, and keywords (`subscriptions`).
* **FR-602 (Compliant Feed & Poll Matching):** Celery background workers shall ingest daily `rss.arxiv.org` announcements and run throttled polling through the centralized 3s rate-limited gateway, deduplicating matches against `sync_logs` and generating user `notifications`.
* **FR-603 (Notification Management):** Users shall view unread match counts in the global header, review matched papers in `/alerts`, mark notifications read, and pause/delete subscriptions.
* **FR-604 (Operational Health & Audit Logging):** The backend shall log upstream arXiv calls (`api_request_logs`) and OAI/RSS sync runs (`sync_logs`), and expose `/health` and `/health/ready` readiness endpoints.

---

## 7. Cross-Cutting UI & Transparency Requirements

* **FR-701 (Light Academic Theme Only):** All 18 pages shall render in a clean light academic theme (`shadcn/ui` + Tailwind CSS) with zero unfinished dark-mode remnants.
* **FR-702 (Functional Completeness):** Every rendered button, filter, tab, modal, and navigation link shall map to real backend functionality or explicit client-side state—zero placeholder/dead controls.
* **FR-703 (Platform Transparency Page):** `/about` shall document arXiv data provenance, native vs. application-derived feature boundaries, rate-limit compliance, and official arXiv interoperability attribution.
