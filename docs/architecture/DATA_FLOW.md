# Data Flow, Caching, Retry & Background Processing Architecture

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-02

---

## 1. Synchronous vs. Asynchronous Flow Classification

| Flow Type | Workflows | Execution Context |
|---|---|---|
| **Synchronous (Interactive HTTP)** | Live Query API search, cached Paper Details, PostgreSQL FTS + `pgvector` semantic search, citation formatting, library/note CRUD, PDF ephemeral streaming, 12-dim comparison (metadata/cached) | FastAPI async event loop (`<= 500ms` cached, bounded wait for live uncached slot) |
| **Asynchronous (Celery Workers)** | OAI-PMH incremental bulk harvesting (`ListRecords`), batch `Sentence Transformers` embedding generation, `BERTopic`/`HDBSCAN` topic clustering over large corpora, daily RSS/polled alert matching, multi-paper PDF/XLSX export builds | Celery workers via Redis broker (`sync_logs` tracked) |

---

## 2. Live Search, Cache, Singleflight & 3s Throttle Flow

```mermaid
sequenceDiagram
    participant U as "Browser SPA"
    participant API as "FastAPI Search Router"
    participant Disc as "Engine 1: Discovery"
    participant Redis as "Redis Cache & Singleflight"
    participant RL as "Global 3s Throttle Lock"
    participant ArXiv as "export.arxiv.org"
    participant PG as "PostgreSQL"

    U->>API: "GET /api/v1/papers/search?q=..."
    API->>Disc: "Validate DTO & normalize query"
    Disc->>Redis: "GET cache:search:{query_hash}"
    alt "Cache Hit"
        Redis-->>Disc: "Cached Atom DTOs"
        Disc->>Disc: "Apply dataset filters (has_doi, etc.)"
        Disc-->>U: "200 OK (cached=true, native_total, filtered_count)"
    else "Cache Miss"
        Disc->>Redis: "Acquire singleflight lock sf:{query_hash}"
        Disc->>RL: "Acquire global arXiv egress slot (>=3.0s spacing)"
        RL->>ArXiv: "HTTPX GET (User-Agent, timeout 30s)"
        ArXiv-->>RL: "Atom 1.0 XML"
        RL->>Disc: "defusedxml parse + canonical normalize"
        Disc->>PG: "Async upsert CC0 papers metadata"
        Disc->>Redis: "SET cache:search:{query_hash} (TTL 30m) & release lock"
        Disc-->>U: "200 OK (cached=false, native_total, filtered_count)"
    end
```

---

## 3. Hybrid Search Flow (Live arXiv + Local Indexed Semantic Search)

```mermaid
flowchart LR
    Q["User Query + Mode\n(keyword | semantic | hybrid)"]
    C["Query Compiler\n(query_builder.py)"]
    Live["Live arXiv Query API\n(Redis Cached + 3s Throttle)"]
    FTS["Local PostgreSQL FTS\n(tsvector title/abstract)"]
    Vec["pgvector Cosine Search\n(Sentence Transformers 384d)"]
    RRF["Reciprocal Rank Fusion (RRF)\n+ Optional User Interest Boost"]
    Post["Dataset Post-Filters\n(has_doi, has_journal_ref, updated_range)"]
    Res["Unified Result DTO\n(provenance tags: arxiv_live | local_semantic)"]

    Q --> C
    C -->|"keyword or hybrid"| Live --> RRF
    Q -->|"local or hybrid"| FTS --> RRF
    Q -->|"semantic or hybrid"| Vec --> RRF
    RRF --> Post --> Res
```

* **Fallback Behavior:** If `export.arxiv.org` is unreachable or its circuit breaker is `OPEN`, hybrid mode transparently serves `Local PostgreSQL FTS + pgvector` results with a `"Live arXiv temporarily unavailable — showing indexed local records"` warning banner.

---

## 4. Metadata Synchronization & Embedding Generation Pipeline (Celery)

```mermaid
flowchart TD
    Beat["Celery Beat\n(Daily Nightly Sync / Manual Seed)"]
    OAI["oai_client.py\n(ListRecords metadataPrefix=arXiv\nwith from/until + resumptionToken)"]
    Throttle["Global 3s Redis Rate Limiter\n(shared with FastAPI)"]
    Parse["defusedxml Normalizer"]
    PG[("PostgreSQL\npapers, authors, categories, sync_logs")]
    EmbedQ["Celery Task: generate_embeddings\n(chunks of 64 unembedded papers)"]
    ST["Sentence Transformers\n(all-MiniLM-L6-v2, 384d)"]
    KW["KeyBERT / TF-IDF\nKeyword Extraction"]
    VecDB[("pgvector paper_embeddings\n& paper_keywords")]

    Beat --> OAI --> Throttle --> Parse --> PG
    PG -->|"New/Updated Abstracts"| EmbedQ
    EmbedQ --> ST --> VecDB
    EmbedQ --> KW --> VecDB
```

---

## 5. Paper Details & Lazy OAI-PMH `arXivRaw` Enrichment

1. User opens `/papers/:arxivId`.
2. Engine 1 reads `papers` + `paper_versions` from PostgreSQL (or fetches via `id_list` on cache miss).
3. If `versions_populated == false` or `license_uri IS NULL`, backend returns immediate Atom metadata (or schedules/awaits bounded lazy fetch) from `oai_client.get_record(arxiv_id, metadata_prefix="arXivRaw")` with `timeout >= 60s`, persisting `v1..vN` and `license_uri` into `paper_versions` and `papers`.

---

## 6. Daily RSS Research Alert Flow

1. Celery Beat triggers `sync_daily_rss` post-midnight EST (Mon–Fri) and scheduled throttled polling for author/keyword alerts.
2. Engine 6 batches unique active category subscriptions into `+`-joined `rss.arxiv.org/atom/<cats>` requests through the 3s throttle.
3. Empty `0`-entry feeds log `status="empty_rollover"` in `sync_logs`.
4. New entries upsert into `papers`, evaluate matching `subscriptions`, deduplicate against `notifications` (`UNIQUE(subscription_id, arxiv_id)`), and insert unread notifications.

---

## 7. Cache Invalidation, Retry & Circuit-Breaker Strategy

### 7.1 Redis Cache Key & TTL Policy

| Key Pattern | TTL | Invalidation Strategy |
|---|---|---|
| `arxiv:search:{sha256}` | `30 min` | Time-based expiry; bypassed only by explicit admin/sync force-refresh |
| `arxiv:paper:{arxiv_id}` | `24 hours` | Invalidated on OAI-PMH update or `vN` increment |
| `arxiv:oai:raw:{arxiv_id}` | `7 days` | Invalidated when OAI `datestamp` advances |
| `arxiv:rss:{cats}` | `60 min` | Replaced on each scheduled Celery RSS poll |
| `analytics:query:{sha256}` | `60 min` | Expires automatically or on new OAI harvest completion |
| `rl:arxiv:last_call` / `rl:arxiv:lock` | `5s` lease | Distributed FIFO pacing guaranteeing `now - last_call >= 3.0s` |

### 7.2 Retry & Circuit Breaker State Machine

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: "5 consecutive 429/503/timeout failures"
    Open --> HalfOpen: "Cooldown elapsed (60s)"
    HalfOpen --> Closed: "Probe request succeeds (HTTP 200)"
    HalfOpen --> Open: "Probe request fails"
```

* **Retry Policy:** Exponential backoff with full jitter (`2s, 4s, 8s`, max 3 retries) honoring `Retry-After` headers when present.
* **Dead-Letter Handling:** Failed Celery sync batches record cursor/`resumptionToken` and error context in `sync_logs` for idempotent retry on the next run.
