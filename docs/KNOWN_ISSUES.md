# Known Issues & Technical Constraints

| ID | Category | Description | Status / Mitigation Plan |
|---|---|---|---|
| **KI-001** | Legacy File Conflict | Root directory contained an older dark-theme static HTML prototype (`index.html`, dated 2025-11-12). | **Resolved (Phase 04)** — Archived cleanly to `docs/legacy_prototype/index.html` and replaced by React + Vite light-theme foundation in `client/`. |
| **KI-002** | arXiv Query API | Search API does not support `lastUpdatedDate:` as a `search_query` field prefix, nor `has_doi`/`has_journal_ref` native filters. | **Design Mitigated** — Handled via `sortBy=lastUpdatedDate`, OAI-PMH datestamps, and badged application-level dataset filters. |
| **KI-003** | arXiv Search Atom XML | Standard Query API `<entry>` returns only one version rather than full `v1..vN` version history. | **Design Mitigated** — Paper Details & Version Explorer will query OAI-PMH `GetRecord` (`metadataPrefix=arXivRaw`). |
| **KI-004** | Author Disambiguation | arXiv Search Atom metadata lacks persistent author identifiers (e.g., ORCID). | **Design Mitigated** — Author Explorer will surface an explicit disambiguation notice and provide co-author/category narrowing. |
| **KI-005** | RSS Schedule | `rss.arxiv.org` feeds return empty feeds on weekends and arXiv holidays. | **Design Mitigated** — Celery alert workers treat empty feeds as normal no-op cycles and log `sync_logs` cleanly. |
| **KI-006** | OAI-PMH Latency | Live `GetRecord` (`arXivRaw`) latency measured at `20.02s` during Phase 02 verification. | **Design Mitigated** — Configure ≥60s HTTP timeout, cache versions/licenses in PostgreSQL (`paper_versions`), and load asynchronously/via Celery. |
| **KI-007** | `id_list` Ordering | Query API `id_list` does not preserve input ID sequence in returned Atom `<entry>` order. | **Design Mitigated** — Batch retrieval services must map entries by canonical `arxiv_id`. |
| **KI-008** | Local Host Runtime | Docker, local PostgreSQL, and local Redis daemons are not installed on this Windows workstation. | **Partially Mitigated (Phase 05)** — Disposable PostgreSQL 18 + `pgvector` tests run locally via `pixeltable-pgserver` in `[dev]`; `docker-compose.yml` remains configured for Docker/Redis environments. |
