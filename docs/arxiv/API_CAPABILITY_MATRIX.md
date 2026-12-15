# arXiv API Capability-to-Feature Matrix

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-01  
> **Acceptance Gate Rule:** Every supported platform feature is explicitly linked to verified official arXiv documentation or identified as **Application-Derived**.

---

## 1. Authoritative arXiv Sources Studied

| Source | Official URL | Coverage |
|---|---|---|
| **arXiv API User's Manual** | `https://info.arxiv.org/help/api/user-manual.html` | Query API parameters, field prefixes, boolean syntax, Atom XML, OpenSearch, namespaces, error entries |
| **arXiv API Terms of Use** | `https://info.arxiv.org/help/api/tou.html` | Rate limits (1 req/3s, 1 connection), CC0 metadata license, e-print copyright, attribution rules |
| **arXiv OAI-PMH Guide** | `https://info.arxiv.org/help/oa/index.html` | OAI-PMH v2.0 endpoint, `oai_dc`/`arXiv`/`arXivRaw`, sets, datestamps, resumption tokens |
| **arXiv RSS Help** | `https://info.arxiv.org/help/rss.html` | RSS 2.0 & Atom daily feeds, `+` multi-category feeds, midnight EST schedule, skipDays |
| **arXiv Category Taxonomy** | `https://arxiv.org/category_taxonomy` | Official archives and subject classes (`cs`, `math`, `physics`, `q-bio`, `q-fin`, `stat`, `eess`, `econ`) |

---

## 2. Capability-to-Feature Mapping (Native vs. Application-Derived)

| Platform Feature | Implementation Classification | Verified Official arXiv Mechanism | Application-Derived Layer |
|---|---|---|---|
| **Simple Keyword & Topic Search** (`/`, `/search`) | **Native + App Compiler** | `export.arxiv.org/api/query` (`search_query=all:...`) | Natural-language tokenization & query-template expansion |
| **Field-Scoped Search** (`/search`, `/search/advanced`) | **Native arXiv** | `search_query` prefixes: `ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all` | Visual field selector & validation |
| **Boolean Logic & Grouping** (`/search/advanced`) | **Native arXiv** | `AND`, `OR`, `ANDNOT`, `"exact phrase"`, `%28...%29` grouping | Visual AST query builder & live URL/query preview |
| **Specific & Versioned Paper Lookup** (`/papers/:id`, `/citations`) | **Native arXiv** | `id_list` (comma-separated modern, legacy, and `vN` IDs) | Batch hydration & local PostgreSQL metadata caching |
| **Pagination & Result Counts** (`/search`) | **Native + App Guardrails** | `start`, `max_results` (≤2,000/req, ≤30,000 offset) + `<opensearch:totalResults>` | Page-size clamp (10–100) & UI ceiling protection |
| **Sorting** (`/search`) | **Native arXiv** | `sortBy` (`relevance`, `submittedDate`, `lastUpdatedDate`), `sortOrder` (`ascending`/`descending`) | Consistent UI sort dropdown |
| **Submission Date Range Filter** (`/search`, `/search/advanced`) | **Native arXiv** | `submittedDate:[YYYYMMDDHHMM TO YYYYMMDDHHMM]` (GMT) | Year/date-picker normalization to GMT timestamps |
| **Last Updated / Has DOI / Has Journal Ref Filters** (`/search`) | **Application-Derived** | *Not supported as `search_query` filters* | Post-fetch filtering over retrieved slices + explicit `Dataset Filter` badge |
| **Paper Details Metadata** (`/papers/:id`) | **Native arXiv** | Atom `<entry>` + `arxiv:` namespace (`primary_category`, `affiliation`, `comment`, `journal_ref`, `doi`) | Normalized DTO + explicit `"Not provided"` indicators |
| **Full Paper Version History (`v1..vN`) & License URI** (`/papers/:id`) | **Native arXiv (OAI-PMH)** | `oaipmh.arxiv.org/oai?verb=GetRecord&metadataPrefix=arXivRaw` (`<version>`, `<license>`) | Lazy enrichment & caching in `paper_versions` |
| **Subject Category Explorer** (`/explore/categories`) | **Native Taxonomy + Live Query/RSS** | Official `category_taxonomy` + `cat:` Query API + `rss.arxiv.org` | Hierarchical tree UI & category stats |
| **Author Explorer & Co-Author Network** (`/explore/authors`) | **Native Query + App Analytics** | `au:` Query API + Atom `<author>` elements | Publication timeline, `NetworkX` co-author graph, disambiguation notice |
| **Recent Research Discovery** (`/`, `/search`) | **Native RSS + Query API** | `rss.arxiv.org/rss|atom/<cat>` + `sortBy=submittedDate` | Deduplication & UI feed cards |
| **Semantic Search & Similar Papers** (`/search`, `/recommendations`) | **Application-Derived** | Candidate abstracts/categories via Query API / OAI-PMH | `Sentence Transformers` + `pgvector` cosine similarity + hybrid fusion |
| **Keyword Extraction & Topic Clustering / Gaps** (`/explore/topics`) | **Application-Derived** | Bounded corpus retrieved via Query API / OAI-PMH | `TF-IDF`, `KeyBERT`, `BERTopic`/`LDA`, `HDBSCAN` + evidence-based gap heuristics |
| **Research Analytics Dashboard** (`/analytics`) | **Application-Derived** | Submission dates & categories from harvested/queried corpus | `Pandas`/`NumPy`/`NetworkX` aggregations + `Recharts` + provenance banner |
| **Reading Workspace & Extraction** (`/workspace/:id`) | **Native Link + App Workspace** | Canonical `arxiv.org/pdf/<id>` + OAI `<license>` | License-checked `PDF.js` viewer, `PyMuPDF` ephemeral extraction, notes/highlights |
| **Paper Comparison (12 Dimensions)** (`/compare`) | **Hybrid (Metadata + App)** | Shared metadata fields from Atom | Ephemeral PDF extraction + explicit `"Unavailable"` markers |
| **Citation Generator (7 Styles)** (`/citations`) | **Application-Derived** | Authentic Atom metadata (`title`, `author`, `published`, `doi`, `journal_ref`) | Deterministic APA/IEEE/MLA/Harvard/Chicago/BibTeX/RIS + missing-field audit |
| **Personal Library & Lit Review Matrix** (`/library`, `/reviews`) | **Application-Derived** | References canonical `arxiv_id` | PostgreSQL collections, folders, tags, statuses, CSV/XLSX/PDF export |
| **Research Discovery Alerts** (`/alerts`) | **Native RSS/API + App Scheduler** | `rss.arxiv.org/atom/<cats>` + throttled Query API polling | Celery matcher, deduplication, notification inbox |
| **Optional AI Summarization / Q&A** (`/workspace/:id`, `/explore/topics`) | **Optional AI Layer** | Grounded strictly in retrieved arXiv abstracts / permitted PDF text | Opt-in LLM (`Groq`/compatible) with `"AI-Generated"` badge & citations |
