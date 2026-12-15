# arXiv API Limitations & Mitigation Architecture

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-04

---

## 1. Documented arXiv API & Data Limitations

| # | Limitation | Technical Reality | Platform Mitigation Strategy |
|---|---|---|---|
| **LIM-01** | **Strict 3-Second Rate Limit & Single Connection** | arXiv Terms of Use allow max 1 request every 3 seconds over 1 simultaneous connection across all machines you control. | Global Redis-coordinated FIFO throttle/lock (`>= 3.0s` spacing) shared by FastAPI & Celery + singleflight request coalescing + Redis TTL caching. |
| **LIM-02** | **Pagination Ceilings (2,000/req · 30,000 max offset)** | A single Query API request returns at most 2,000 items, and `start` cannot exceed the 30,000-result window. | Clamp UI page sizes (`10–100`), prevent invalid page jumps past 30,000, and route large-scale analytics/corpus building through OAI-PMH harvesting. |
| **LIM-03** | **No `lastUpdatedDate:` Search Prefix** | `lastUpdatedDate` works in `sortBy`, **not** inside `search_query` (causes empty/failed searches). | Use `sortBy=lastUpdatedDate` natively; apply date-window filtering on retrieved slices or OAI-PMH `from`/`until` modification datestamps. |
| **LIM-04** | **No Native `has_doi` or `has_journal_ref` Filters** | `search_query` cannot filter by field presence/non-null status. | Filter retrieved slices in the backend search service and explicitly mark these controls as **Dataset Filters** in the UI. |
| **LIM-05** | **Single-Version View in Search Atom Feed** | Search API `<entry>` omits historical version timestamps (`v1`, `v2`, ...). | Fetch `OAI-PMH GetRecord` (`metadataPrefix=arXivRaw`) lazily on `/papers/:arxivId` to display authentic `v1..vN` history and `<license>`. |
| **LIM-06** | **No Full-Text Search in Query API** | Query API indexes metadata & abstracts only—not PDF body text, tables, or equations. | Use `Sentence Transformers` + `pgvector` over titles/abstracts globally, and optional ephemeral `PyMuPDF` extraction for user-selected comparison/Q&A papers. |
| **LIM-07** | **No Citation Counts, Impact Factors, or Peer-Review Guarantee** | arXiv is a preprint archive and provides zero citation counts or h-index values. | Strictly prohibit fabricating metrics; display preprint badge + self-reported `doi`/`journal_ref` only when present. |
| **LIM-08** | **Sparse Affiliations & No Persistent Author IDs** | `<arxiv:affiliation>` is optional and often omitted; author names lack persistent IDs (e.g., ORCID). | Store affiliations only when present; display an explicit homonym/disambiguation notice in Author Explorer. |
| **LIM-09** | **Restricted PDF Redistribution** | CC0 applies to descriptive metadata, **not** full-text PDFs. | Store metadata only; check `<license>` URI; stream ephemerally for authenticated reader sessions or link directly to `arxiv.org/pdf/<id>`. |
| **LIM-10** | **arXiv-Only Domain Coverage** | Excludes literature never deposited on arXiv (e.g., many clinical medicine, law, or closed-access journals). | Disclose arXiv-only coverage prominently in `/analytics`, `/explore/topics`, and `/about`. |

---

## 2. Native vs. Application-Derived Boundary Summary

* **Native arXiv Responsibilities:** Keyword/boolean/field search, `id_list`, `submittedDate` range, `sortBy`/`sortOrder`, Atom metadata, OAI-PMH `arXivRaw` version histories & bulk harvesting, RSS daily category feeds.
* **Application-Derived Responsibilities:** Redis caching/throttling, `has_doi`/`has_journal_ref` dataset filtering, `TF-IDF`/`KeyBERT` keywords, `Sentence Transformers` + `pgvector` semantic search, `BERTopic`/`HDBSCAN` topic clustering, evidence-based gap hypotheses, `Pandas`/`NetworkX` analytics, `PDF.js` workspace, `PyMuPDF` extraction, 12-dimension comparison, 7-format citations, personal library, literature review matrix + CSV/XLSX/PDF exports, user alerts, and optional opt-in LLM assistance.
