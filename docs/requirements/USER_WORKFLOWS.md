# User Workflows — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-06

---

## 1. Master End-to-End Student Research Lifecycle Workflow (`WF-MASTER`)

```mermaid
flowchart LR
    W1["1. Home / Topic Explorer\nIdentify Subdomains & Keywords"]
    W2["2. Search & Advanced Builder\nExecute Native + Semantic Queries"]
    W3["3. Filter & Recommendations\nRefine by Date, Category, DOI, Similarity"]
    W4["4. Paper Details & Reader\nInspect Versions, Read PDF, Take Notes"]
    W5["5. Compare & Analytics\n12-Dim Matrix & Trend Charts"]
    W6["6. Gap Investigation\nInspect Cluster & Limitation Signals"]
    W7["7. Library, Cite & Review\nOrganize, Format 7 Styles, Export CSV/XLSX/PDF"]
    W8["8. Alerts\nTrack New Preprints via RSS & Polling"]

    W1 --> W2 --> W3 --> W4 --> W5 --> W6 --> W7 --> W8
```

---

## 2. Detailed Functional Workflows

### 2.1 Discovery & Advanced Search Workflow (`WF-DISC`)
1. **Entry:** User lands on **Home (`/`)** or **Research Search (`/search`)** and enters a topic (e.g., `Machine Learning for Logistics Delay Prediction`) or clicks **Advanced Search (`/search/advanced`)**.
2. **Query Construction:**
   * Simple mode expands into safe `all:` terms or hybrid keyword + semantic search.
   * Advanced mode lets the user combine `ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all`, `AND`/`OR`/`ANDNOT`, grouping, and `submittedDate` ranges, displaying a live raw `search_query` preview and **"Test arXiv Query"** button.
3. **Backend Execution:** FastAPI validates input → checks Redis cache / singleflight lock → if miss, acquires 3-second Redis throttle slot → queries `export.arxiv.org/api/query` → parses via `defusedxml` → applies any application-level post-filters (`has_doi`, `has_journal_ref`, `lastUpdatedDate` window) → logs `search_history` (if signed in).
4. **Result Interaction:** User inspects cards showing `native_total_results` vs. `filtered_count`, toggles **Add to Compare**, **Save to Library**, **Cite**, or opens **Paper Details (`/papers/:arxivId`)**.
5. **Edge Paths:**
   * *Zero Results:* Show query-broadening hints (remove `ANDNOT`, widen `submittedDate`, switch `ti:` to `all:`).
   * *Upstream 429/503/Timeout:* Serve cached fallback if available with staleness banner, or display queued/retry status cleanly.

### 2.2 Topic, Category & Author Exploration Workflow (`WF-EXPLORE`)
1. **Category Explorer (`/explore/categories`):** User browses official arXiv archives → drills into subcategory (e.g., `cs.LG`) → views description & latest RSS/API papers → launches filtered `/search?cat=cs.LG`.
2. **Author Explorer (`/explore/authors`):** User enters author name → backend runs `au:` query + local aggregation → displays paper list, year histogram, category breakdown, co-author list, and explicit author-name disambiguation warning.
3. **Topic Explorer (`/explore/topics`):** User enters broad topic → backend checks indexed corpus or fetches bounded sample slice → runs `TF-IDF`/`KeyBERT` + `BERTopic`/`HDBSCAN` clustering → renders subdomain clusters, keywords, common methodologies, emerging areas, and **evidence-based potential gap signals** linked to supporting papers.

### 2.3 Reading, Comparison & Optional AI Workflow (`WF-DOC`)
1. **Paper Details (`/papers/:arxivId`):** Displays Atom metadata + lazily fetched OAI-PMH `arXivRaw` version history (`v1..vN`) + license URI + similar papers (`Engine 2`).
2. **Reading Workspace (`/workspace/:arxivId`):**
   * Backend checks `license_uri`; if streaming is permitted, delivers ephemeral `PDF.js` stream (no-store); otherwise provides direct canonical `arxiv.org/pdf/<id>` embed/link fallback.
   * User zooms, navigates pages, jumps to sections, saves **Notes**, **Highlights**, **Bookmarks**, and **Reading Progress** (`0–100%`).
   * If AI opt-in is enabled, user triggers **Summarize**, **Simplify Abstract**, or **Ask Question** → `PyMuPDF` extracts text ephemerally → LLM responds with explicit `"AI-Generated"` badge and page/section citations.
3. **Comparison (`/compare`):** User picks 2–5 papers from Search or Library → backend renders 12-dimension comparison matrix → fields absent from arXiv metadata remain marked `Unavailable` unless extracted on user request from permitted PDFs.

### 2.4 Analytics Workflow (`WF-ANLY`)
1. User opens **Research Analytics (`/analytics`)** and defines scope (search query, category, date span, or saved collection).
2. Backend aggregates cached/OAI-harvested papers using `Pandas`/`NumPy` and `NetworkX`.
3. Interactive `Recharts` panels render: yearly paper count, publication trends, YoY growth, category donut, active authors, keyword frequency, and topic co-occurrence heatmap.
4. Every chart view displays a persistent **Dataset Provenance Banner** (sample size $N$, date range, arXiv-only scope, sampling caveats).

### 2.5 Library, Citations & Literature Review Workflow (`WF-WORK`)
1. **Organize (`/library`):** Signed-in user creates nested project folders, applies tags, updates reading statuses (`To Read`, `Currently Reading`, `Completed`, `Important`, `Under Review`), and reviews search/reading history.
2. **Cite (`/citations`):** User selects 1 or more papers (by arXiv ID or from Library), picks format (`APA`, `IEEE`, `MLA`, `Harvard`, `Chicago`, `BibTeX`, `RIS`), inspects live preview + missing-metadata warnings, and copies or downloads `.bib`/`.ris`.
3. **Literature Review (`/reviews`):** User creates a review workspace → defines problem statement & research questions → imports papers from Library → fills/updates 12-dimension matrix rows (manual or extracted) → synthesizes gaps → exports clean **CSV**, **Excel (`.xlsx`)**, or **PDF** report.

### 2.6 Research Monitoring & Alerts Workflow (`WF-MON`)
1. User visits **Research Alerts (`/alerts`)**, chooses alert type (`topic`, `author`, `category`, `keyword`), sets query value and frequency, and saves subscription.
2. Celery beat triggers daily `rss.arxiv.org` ingestion (Mon–Fri post-announcement) and scheduled throttled polling through the global 3s queue.
3. Matched papers deduplicate against prior `sync_logs` and insert `notifications`.
4. Header bell increments; user clicks notification → reviews matched paper summary → opens Paper Details or saves directly to Library.
