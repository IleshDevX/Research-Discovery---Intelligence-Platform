# Acceptance Criteria & Feature Traceability — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-08  
> **Phase 01 Gate Rule:** Every planned feature has a defined purpose, user workflow, and measurable acceptance criteria.

---

## 1. Feature-to-Purpose-Workflow-Acceptance Traceability Matrix

| Feature Area (Pages) | Defined Purpose | Workflow Ref | Measurable Acceptance Criteria (`AC`) |
|---|---|---|---|
| **1. Research Search Engine** (`/`, `/search`, `/search/advanced`) | Enable students to discover arXiv papers via simple topics, all 9 fields, phrases, `AND`/`OR`/`ANDNOT`, grouping, and `id_list`. | `WF-DISC` (`US-001`, `US-002`) | `AC-01`: All 9 field prefixes (`ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all`), boolean operators, quotes, and `%28...%29` grouping compile cleanly and pass `pytest` unit/integration tests; Advanced Builder live-renders raw query preview; 0 direct frontend calls to `export.arxiv.org`. |
| **2. Advanced Filtering, Sorting & Pagination** (`/search`) | Let users refine and paginate results while distinguishing upstream arXiv filters from dataset post-filters. | `WF-DISC` (`US-003`) | `AC-02`: `sortBy` (`relevance`, `submittedDate`, `lastUpdatedDate`), `submittedDate` range, and `has_doi`/`has_journal_ref` dataset filters all update results accurately; UI displays explicit `Native` vs. `Dataset` badges plus both `native_total_results` and `filtered_count`; pagination respects `max_results` and 30k offset bounds. |
| **3. Research Topic Explorer** (`/explore/topics`) | Help students decompose broad topics into subdomains, keywords, methodologies, emerging areas, and gap candidates without an LLM. | `WF-EXPLORE` (`US-008`, `US-009`) | `AC-03`: Given a topic query with $\ge 20$ retrieved papers, `BERTopic`/`HDBSCAN` + `KeyBERT` returns $\ge 2$ labeled clusters, top keywords, and supporting `arxiv_id` lists in $< 5\text{s}$ (cached/indexed) with zero LLM dependency and explicit sample-scope disclaimers. |
| **4. Paper Details & Version Explorer** (`/papers/:arxivId`) | Present complete, non-fabricated metadata, `v1..vN` version history, license URI, and canonical links. | `WF-DOC` (`US-004`) | `AC-04`: Atom fields + OAI-PMH `arXivRaw` versions render accurately; missing optional fields display `"Not provided in arXiv metadata"` (0 fabricated DOIs/journals/affiliations); canonical `abs` and `pdf` URLs link directly to `arxiv.org`. |
| **5. Recommendation Engine** (`/recommendations`, `/papers/:arxivId`) | Surface relevant related literature using hybrid metadata, semantic embeddings, and user library signals. | `WF-EXPLORE` (`US-006`, `US-007`) | `AC-05`: Returns top-$k$ recommendations backed by `pgvector` cosine similarity + shared categories/authors/keywords; every recommendation displays a human-readable match explanation and excludes the seed paper. |
| **6. Research Reading Workspace** (`/workspace/:arxivId`) | Provide a focused reading environment with `PDF.js`, progress persistence, notes, highlights, and bookmarks while respecting licenses. | `WF-DOC` (`US-012`, `US-016`) | `AC-06`: `PDF.js` renders permitted papers with zoom, fullscreen, and page jump; `last_page`, `progress_pct`, notes, highlights, and bookmarks persist in PostgreSQL per authenticated user; restrictive licenses fall back cleanly to canonical `arxiv.org/pdf/<id>` links. |
| **7. Paper Comparison** (`/compare`) | Enable structured side-by-side evaluation of 2–5 papers across 12 academic dimensions. | `WF-DOC` (`US-013`) | `AC-07`: Accepts 2–5 `arxiv_id`s; populates arXiv metadata dimensions automatically, attaches page provenance for extracted fields, and labels unextracted/missing dimensions explicitly as `"Unavailable"`. |
| **8. Research Analytics Dashboard** (`/analytics`) | Visualize publication trends, category splits, active authors, keywords, and topic relationships responsibly. | `WF-ANLY` (`US-010`, `US-011`) | `AC-08`: Interactive `Recharts` bar, line, donut, heatmap, and keyword charts render from real `Pandas`/`NetworkX` aggregations; 100% of views display a **Dataset Provenance Banner** (query, $N$, date span, sampling caveats). |
| **9. Category & Author Explorers** (`/explore/categories`, `/explore/authors`) | Enable taxonomy-driven browsing and author output/co-author inspection with transparent caveats. | `WF-EXPLORE` (`US-005`) | `AC-09`: Category Explorer renders the full official arXiv taxonomy and launches filtered searches; Author Explorer shows papers, year counts, co-authors, and a visible homonym/disambiguation notice. |
| **10. Citation & Reference Generator** (`/citations`, `/papers/:arxivId`) | Generate accurate academic citations without fabricating missing publication fields. | `WF-WORK` (`US-018`) | `AC-10`: Deterministically formats single and bulk citations in all 7 styles (APA, IEEE, MLA, Harvard, Chicago, BibTeX, RIS); copy and `.bib`/`.ris` download work; missing DOI/`journal_ref` triggers an explicit metadata warning. |
| **11. Personal Research Library & Dashboard** (`/library`, `/dashboard`, `/settings`) | Persist user-organized papers, folders, tags, reading statuses, history, and preferences. | `WF-WORK` (`US-015`) | `AC-11`: Authenticated CRUD works for saved papers, favorites, nested folders, custom tags, all 5 reading statuses (`To Read`, `Currently Reading`, `Completed`, `Important`, `Under Review`), and settings; strict tenant isolation verified by negative auth tests. |
| **12. Literature Review Workspace & Export** (`/reviews`) | Structure thesis/survey synthesis and export clean deliverables. | `WF-WORK` (`US-017`) | `AC-12`: Users can define problem statements, edit matrix rows across papers, and download valid, non-empty **CSV**, **Excel (`.xlsx`)**, and **PDF** files containing all matrix fields and authentic citations. |
| **13. Research Discovery Alerts** (`/alerts`) | Notify researchers of new matching arXiv preprints automatically and compliantly. | `WF-MON` (`US-019`) | `AC-13`: Users can create/pause/delete topic, author, category, and keyword alerts; Celery RSS/polling worker inserts deduplicated notifications using the global 3s throttle without duplicate alerts on repeated runs. |
| **14. Optional AI Intelligence Layer** (`/workspace/:id`, `/search`, `/explore/topics`, `/about`) | Enhance comprehension and synthesis without making LLMs mandatory. | `WF-DOC`, `WF-EXPLORE` (`US-014`) | `AC-14`: With `AI_ENABLED=false`, all core discovery, semantic search, clustering, analytics, library, citation, and alert tests pass 100%; when enabled, every AI output bears `"AI-Generated"` badge + source paper/page citations. |

---

## 2. Final Product Quantitative Release Gates

| Dimension | Measurable Target | Verification Method |
|---|---|---|
| **arXiv Rate Compliance** | $\ge 3.0\text{s}$ inter-request spacing, max 1 concurrent connection globally | `pytest` concurrency burst test + `api_request_logs` audit |
| **XML Security** | 100% XXE / billion-laughs payloads rejected safely | `pytest` security fixtures on `defusedxml` parser |
| **Latency (Cached / Local)** | Cached search $< 500\text{ ms}$ p95; `pgvector` semantic search $< 800\text{ ms}$ p95 | FastAPI benchmark test suite |
| **Test Coverage & E2E** | $\ge 85\%$ backend core coverage; 100% pass on 18-page Playwright smoke & workflow suite | CI (`pytest --cov`, `vitest`, `playwright`) |
| **UI & Accessibility** | 0 dead interactive controls; WCAG 2.1 AA contrast & keyboard navigation; Light theme only | Playwright accessibility & UI audit |
| **Integrity** | 0 fabricated DOIs/citations/papers; 100% analytics charts show provenance banner | Automated schema assertions + manual QA checklist |
