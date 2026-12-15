# User Stories & Acceptance Criteria — Research Discovery & Intelligence Platform

> **Phase:** 01 — Project Requirement Analysis  
> **Document ID:** REQ-05

---

## 1. Engine 1 — Research Discovery User Stories

* **US-001 (Simple Topic Discovery — Undergraduate):**  
  As an undergraduate student, I want to type a plain topic like *"Artificial Intelligence in Healthcare"* on the Home or Search page so that I immediately get relevant arXiv papers without knowing query syntax.  
  * **Given** I enter `"Artificial Intelligence in Healthcare"` and submit, **When** the backend compiles and executes the search, **Then** matching arXiv paper cards load with title, authors, primary category, submission date, abstract snippet, and canonical arXiv links.

* **US-002 (Visual Boolean Query Builder — Postgraduate):**  
  As a postgraduate researcher, I want to construct complex queries using fields (`ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all`), `AND`/`OR`/`ANDNOT`, exact phrases, and date ranges in `/search/advanced` so that I achieve high-precision recall.  
  * **Given** I add primary terms, excluded keywords, and a `submittedDate` range, **When** I inspect the preview box, **Then** I see the exact valid arXiv `search_query` string, can copy it, and can run it to view normalized results.

* **US-003 (Transparent Native vs. Dataset Filtering):**  
  As a researcher, I want filters to clearly show whether they run on arXiv natively or filter the retrieved dataset locally so that I never misinterpret result totals.  
  * **Given** I toggle `"Has DOI"` and `"Submitted 2023–2026"`, **When** results update, **Then** `"Submitted 2023–2026"` is badged `Native arXiv Filter`, `"Has DOI"` is badged `Dataset Filter`, and both `native_total_results` and `filtered_count` are displayed.

* **US-004 (Paper Details & Authentic Version History):**  
  As a researcher, I want `/papers/:arxivId` to display every authentic arXiv metadata field, `v1..vN` version timeline, and missing-field indicators so that I can verify paper provenance before citing it.  
  * **Given** a paper with 3 versions and no DOI, **When** I open `/papers/:arxivId`, **Then** versions `v1`, `v2`, and `v3` from OAI-PMH `arXivRaw` appear alongside license info, while DOI explicitly reads `"Not provided in arXiv metadata"`.

* **US-005 (Subject Category & Author Exploration):**  
  As a student exploring a field, I want to browse arXiv's category taxonomy (`/explore/categories`) and inspect an author's output (`/explore/authors`) so that I discover core venues and active researchers.  
  * **Given** I select `cs.CL` or search an author name, **When** the explorer loads, **Then** I see category descriptions/recent papers or the author's papers, publication timeline, co-authors, and a name-disambiguation notice.

---

## 2. Engine 2 — Research Intelligence User Stories

* **US-006 (Semantic Search Without LLM):**  
  As a researcher, I want semantic search powered by `Sentence Transformers` + `pgvector` so that I still find relevant papers when authors use synonyms (e.g., *"delivery delay"* vs. *"supply chain disruption"*).  
  * **Given** an indexed corpus and no external LLM configured, **When** I run hybrid/semantic search, **Then** results rank by combined keyword + vector cosine similarity with relevance scores visible.

* **US-007 (Explainable Similar Paper Recommendations):**  
  As a student viewing a paper or `/recommendations`, I want related paper suggestions with clear explanations so that I can expand my bibliography systematically.  
  * **Given** a seed paper or saved library profile, **When** recommendations load, **Then** each recommended paper displays its match basis (e.g., abstract similarity, shared categories, common authors, or user interests).

* **US-008 (Topic Explorer & Subdomain Mapping):**  
  As a student choosing a thesis topic, I want `/explore/topics` to cluster a broad domain into subdomains, frequent `KeyBERT`/`TF-IDF` keywords, emerging areas, and common methodologies.  
  * **Given** I submit `"Artificial Intelligence in Healthcare"`, **When** clustering completes over the retrieved sample, **Then** I see distinct clusters (e.g., medical imaging, clinical decision support, explainable AI), top keywords, and linked papers.

* **US-009 (Evidence-Based Potential Research Gap Suggestions):**  
  As a PhD student, I want `/explore/topics` to highlight sparse cluster intersections and recurring limitation themes grounded in retrieved papers so that I can investigate promising research directions responsibly.  
  * **Given** a clustered topic corpus, **When** gap analysis runs, **Then** each suggested gap links directly to supporting `arxiv_id` evidence and displays an explicit disclaimer that findings reflect the analyzed arXiv sample only.

---

## 3. Engine 3 — Research Analytics User Stories

* **US-010 (Publication Trends & Category Analytics):**  
  As a faculty advisor or student, I want interactive bar, line, donut, heatmap, and keyword charts on `/analytics` so that I can understand growth and active subfields in a topic.  
  * **Given** I run analytics on a topic or category slice, **When** `Recharts` visualizations render, **Then** a prominent **Dataset Scope & Limitations Banner** states the exact query, sample count ($N$), date range, and arXiv-only coverage.

* **US-011 (Author & Keyword Relationship Graphs):**  
  As a researcher, I want to see active authors and keyword co-occurrence networks in the retrieved dataset so that I spot leading collaborations and terminology shifts.  
  * **Given** an analytics dataset of $\ge 20$ papers, **When** the `NetworkX` co-occurrence computation finishes, **Then** top authors and keyword pairs render cleanly without fabricated counts.

---

## 4. Engine 4 — Document Intelligence User Stories

* **US-012 (Integrated PDF Reading Workspace):**  
  As a student, I want to read a paper in `/workspace/:arxivId` with fullscreen mode, zoom, page jump, and progress saving so that I stay focused without switching apps.  
  * **Given** a paper with a permissive arXiv distribution license, **When** I open `/workspace/:arxivId` and navigate to page 6, **Then** the `PDF.js` canvas renders smoothly, progress saves automatically, and canonical `abs`/`pdf` links remain accessible.

* **US-013 (12-Dimension Side-by-Side Paper Comparison):**  
  As a researcher, I want to compare 2–5 selected papers side by side on `/compare` across objectives, methodologies, datasets, algorithms, metrics, findings, limitations, and future scope.  
  * **Given** I select 3 papers, **When** the matrix renders, **Then** arXiv metadata fields populate immediately, extracted PDF fields show page citations where available, and missing/unextracted cells clearly state `"Unavailable"`.

* **US-014 (Optional Grounded AI Assistance):**  
  As a user who opted into AI features in `/settings`, I want to simplify an abstract or ask a question about an open-license paper with verifiable citations.  
  * **Given** AI features are enabled, **When** I ask a question in `/workspace/:arxivId`, **Then** the response includes an `"AI-Generated — Verify Against Source"` badge and cites specific paper sections/pages.

---

## 5. Engine 5 — Research Workspace & Citations User Stories

* **US-015 (Personal Research Library & Project Organization):**  
  As a student, I want to save papers, mark favorites, assign reading statuses (`To Read` → `Under Review`), add tags, and organize them into nested project folders in `/library`.  
  * **Given** I am signed in, **When** I save a paper into folder `"Thesis Chapter 2"` with status `Currently Reading` and tag `baseline`, **Then** it persists in PostgreSQL and filters accurately across `/library` and `/dashboard`.

* **US-016 (Notes, Highlights & Bookmarks):**  
  As a postgraduate student, I want to highlight passages, bookmark key pages, and write structured notes inside `/workspace/:arxivId` so that my reading insights stay linked to the exact paper and page.  
  * **Given** I create a note on page 4 and a bookmark `"Ablation Table"`, **When** I reopen the paper later, **Then** all notes, highlights, and bookmarks reload in place.

* **US-017 (Literature Review Matrix & Multi-Format Export):**  
  As a researcher writing a survey or thesis, I want `/reviews` to organize my problem definition, selected papers, and structured comparison matrix, and export it to **CSV, Excel (`.xlsx`), and PDF**.  
  * **Given** a literature review with 5 annotated papers, **When** I click Export as `XLSX` or `PDF`, **Then** a valid, well-formatted file downloads containing all matrix columns and authentic citations.

* **US-018 (Accurate Multi-Style Citation Generator):**  
  As a student, I want `/citations` to format single or bulk citations in **APA, IEEE, MLA, Harvard, Chicago, BibTeX, and RIS** and alert me to missing metadata rather than inventing values.  
  * **Given** I select 4 papers and choose `BibTeX` or `APA`, **When** preview renders, **Then** every citation formats accurately using only real metadata, flags missing DOIs/journals, and supports 1-click Copy or file download.

---

## 6. Engine 6 — Research Monitoring User Stories

* **US-019 (Topic, Author & Category Research Alerts):**  
  As a researcher, I want to subscribe to specific topics, authors, categories, or keywords on `/alerts` so that I am notified automatically when new matching arXiv preprints appear.  
  * **Given** I create an alert for category `cs.AI` + keyword `"reasoning"`, **When** the daily RSS/polling job detects new matching papers, **Then** notifications appear in `/alerts` and the header badge without duplicate alerts.

* **US-020 (System Health & Platform Transparency):**  
  As a user or administrator, I want `/about` and `/health/ready` to transparently explain native vs. application capabilities and monitor arXiv sync/rate-limit health.  
  * **Given** I visit `/about`, **When** the page loads, **Then** I see the capability distinction matrix, arXiv attribution, and non-fabrication commitment.
