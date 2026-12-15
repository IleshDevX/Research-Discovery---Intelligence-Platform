# arXiv OAI-PMH v2.0 Harvesting & Synchronization Guide

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-05  
> **Endpoint:** `https://oaipmh.arxiv.org/oai`  
> **Official Source:** `https://info.arxiv.org/help/oa/index.html`

---

## 1. Purpose in Platform Architecture

While `export.arxiv.org/api/query` handles interactive user queries, **OAI-PMH v2.0** serves two critical roles that the Query API cannot perform cleanly:
1. **Paper Version History & License Lookup (`GetRecord`):** Retrieves authentic `v1..vN` submission timestamps and per-paper `<license>` URIs via `metadataPrefix=arXivRaw`.
2. **Bulk & Incremental Local Index Synchronization (`ListRecords`):** Harvests metadata nightly into PostgreSQL without hammering interactive Query API pagination limits.

---

## 2. Supported OAI-PMH Verbs & Metadata Formats

### 2.1 Core Verbs
* `Identify`: Verifies server identity, earliest datestamp, and granularity (`YYYY-MM-DD`).
* `ListSets`: Enumerates selective subject sets (e.g., `cs`, `math`, `physics:hep-th`).
* `ListMetadataFormats`: Lists supported schemas (`oai_dc`, `arXiv`, `arXivRaw`).
* `GetRecord`: Fetches a single paper by OAI identifier (`oai:arXiv.org:<arxiv_id>`, e.g., `oai:arXiv.org:1706.03762`).
* `ListRecords`: Paginates bulk records using `from`/`until` modification datestamps, optional `set`, and `resumptionToken`.

### 2.2 Metadata Formats

| `metadataPrefix` | Contents | Platform Usage |
|---|---|---|
| `oai_dc` | Simple Dublin Core | Interoperability baseline only (too lossy for primary use). |
| `arXiv` | Latest version metadata with separated author names (`forenames`/`keyname`), categories, `doi`, `journal_ref`, and `<license>` URI | Clean incremental metadata sync into `papers`, `authors`, `categories`. |
| `arXivRaw` | Internal arXiv storage schema including complete `<version version="vN"><date>...</date><size>...</size><source_type>...</source_type></version>` history and `<license>` | Primary format for **Paper Version Explorer** (`/papers/:id/versions`) and license verification. |

---

## 3. Incremental Sync, Resumption Tokens & Operational Caveats

1. **Datestamps Are Modification Dates, Not Original Submission Dates:** `from` and `until` filter by last metadata modification `datestamp` (updated nightly after announcement runs), **not** initial `v1` submission month.
2. **Resumption Token Discipline:** Large `ListRecords` harvests return `<resumptionToken cursor="..." completeListSize="...">...</resumptionToken>`. Each subsequent call **must** pass through the global 3-second Redis throttle lock (`>= 3.0s` spacing) and persist the latest token/datestamp in `sync_logs` for crash-safe resumption.
3. **Observed Higher Latency:** Live verification in Phase 02 measured `GetRecord` (`arXivRaw`) latency at `20.02s`. Therefore:
   * Set HTTP client timeout $\ge 60\text{s}$ for OAI-PMH requests.
   * Never block interactive search cards on OAI-PMH; fetch `GetRecord` lazily on Paper Details with PostgreSQL caching (`paper_versions`), and run `ListRecords` exclusively in Celery background workers.
4. **XML Security:** Parse all OAI-PMH XML responses strictly via `defusedxml`.
