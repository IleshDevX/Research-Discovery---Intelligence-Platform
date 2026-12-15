# arXiv Live Connectivity & Verification Test Results (Phase 02)

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-08  
> **Test Date:** 2026-12-15 (`~05:23–05:25 UTC`)  
> **Compliance:** Executed sequentially from an isolated scratch script outside the repository with **3.2-second inter-request throttling** and single connection. Zero production integration code created.

---

## 1. Summary of Live Endpoint Tests

| Test ID | Service & Request | HTTP | Latency | Payload Size | Key Observed Outcome |
|---|---|---|---|---|---|
| **T-01** | **Query API Search** (`search_query=cat:cs.AI+AND+ti:transformer&start=0&max_results=2&sortBy=submittedDate&sortOrder=descending`) | `200` | `0.56s` | `6,035 B` | Valid Atom 1.0 + OpenSearch (`totalResults=5528`, `startIndex=0`, `itemsPerPage=2`). Returned 2 entries. |
| **T-02** | **Query API `id_list`** (`id_list=1706.03762v5,hep-th/9901001`) | `200` | `0.43s` | `4,113 B` | Returned both legacy (`hep-th/9901001v3` with `doi` & `journal_ref`) and version-pinned modern ID (`1706.03762v5`). |
| **T-03** | **OAI-PMH `GetRecord`** (`verb=GetRecord&identifier=oai:arXiv.org:1706.03762&metadataPrefix=arXivRaw`) | `200` | `20.02s` | `4,099 B` | Returned full version history `['v1'..'v7']`, `datestamp=2023-08-03`, and `<license>` URI. |
| **T-04** | **RSS/Atom Feed (`atom`)** (`https://rss.arxiv.org/atom/cs.AI`) | `200` | `0.31s` | `495 B` | Valid Atom feed (`updated=2026-12-15T05:00:01Z`) with `0` entries (rollover/non-announcement state). |
| **T-05** | **RSS 2.0 Feed (`rss`)** (`https://rss.arxiv.org/rss/cs.AI`) | `200` | `<1.0s` | `892 B` | Valid RSS 2.0 XML declaring `arxiv`, `dc`, `atom`, and `content` namespaces with `0` items. |

---

## 2. Empirical Findings Impacting Architecture (Phases 03–15)

1. **`cat:` Matches Cross-Listed Categories:** In **T-01**, searching `cat:cs.AI` returned entry `2612.21220v1` whose `<arxiv:primary_category>` was `cs.CV` (with `cs.AI` as a secondary `<category>`). UI filters must clarify that category queries match both primary and cross-listed categories.
2. **Optional Fields Frequently Absent:** Both recent preprints in **T-01** (`2612.21220v1`, `2612.21183v1`) and `1706.03762v5` in **T-02** returned `affiliations=0`, `doi=None`, and `journal_ref=None`, whereas `hep-th/9901001v3` returned `doi=10.1143/PTP.101.1155` and `journal_ref=Prog.Theor.Phys.101:1155-1164,1999`. Parsers and citation formatters must treat these fields as nullable and display `"Not provided"` cleanly.
3. **`id_list` Return Order Not Guaranteed:** In **T-02**, requesting `1706.03762v5,hep-th/9901001` returned `hep-th/9901001v3` first and `1706.03762v5` second. Backend callers mapping batch lookups must key results by canonical `arxiv_id` rather than positional index.
4. **OAI-PMH Latency & Version Richness:** **T-03** confirmed OAI-PMH `arXivRaw` provides authentic `v1..v7` versions and `<license>http://arxiv.org/licenses/nonexclusive-distrib/1.0/</license>`, while Query API **T-02** returned only the single requested `v5`. However, OAI-PMH latency was **`20.02s`**, proving the necessity of $\ge 60\text{s}$ timeouts, lazy caching, and background Celery syncs.
5. **Empty RSS/Atom Feeds Are Normal:** **T-04** and **T-05** returned valid `HTTP 200` XML with 0 entries at `05:00 UTC`. Alert workers must treat 0-entry feeds as normal no-op cycles.
