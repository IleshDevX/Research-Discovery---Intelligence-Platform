# Database Architecture & Schema Reference (PostgreSQL + pgvector)

> **Phase:** 05 — Database Architecture and Migrations  
> **ORM & Migration Stack:** SQLAlchemy 2.0 (async) · `asyncpg` · `pgvector` · Alembic

---

## 1. Schema Design Principles

1. **Modern & Legacy arXiv ID Support:** `papers.arxiv_id` stores canonical base identifiers (`2303.08774`, `0710.3491`, `hep-th/9901001`, `math.QA/0309123`) enforced by `ck_papers_valid_canonical_arxiv_id`, strictly separated from version suffixes stored in `paper_versions`.
2. **Author Ordering & Homonym Preservation:** `paper_authors` enforces `UNIQUE(arxiv_id, position)` (`position >= 1`), while `authors.display_name` and `authors.normalized_name` are **intentionally non-unique** because arXiv lacks persistent author IDs (e.g., ORCID). Identical names are never assumed to represent the same physical person.
3. **Search & Vector Indexing:**
   * `papers.search_vector`: PostgreSQL stored generated `TSVECTOR` (`title || ' ' || abstract`) indexed with **GIN** (`ix_papers_search_vector_gin`).
   * `paper_embeddings.embedding`: `pgvector` `VECTOR(384)` indexed with **HNSW** cosine ops (`ix_paper_embeddings_hnsw_cosine`).
4. **Strict User Data Isolation & Provenance:** Every workspace/monitoring user table carries `user_id REFERENCES users(id) ON DELETE CASCADE`, and metadata/NLP/review tables carry provenance & sync timestamps (`metadata_source`, `oai_datestamp`, `first_fetched_at`, `last_synced_at`, `provenance`).
5. **No Bulk PDFs & No Fabricated Papers:** Only CC0 descriptive metadata, derived intelligence, and user workspace artifacts are stored; `categories` is seeded exclusively with the **155 verified official arXiv subject categories**.

---

## 2. Table Inventory (24 Domain Tables)

| Group | Tables |
|---|---|
| **Accounts & Auth** | `users`, `user_profiles`, `refresh_tokens` |
| **Papers & Taxonomy** | `papers`, `paper_versions`, `authors`, `paper_authors`, `categories`, `paper_categories` |
| **Intelligence** | `paper_keywords`, `paper_embeddings` |
| **Workspace** | `search_history`, `research_projects`, `saved_papers`, `collections`, `collection_papers`, `research_notes`, `reading_progress`, `literature_reviews`, `review_entries`, `saved_comparisons` |
| **Monitoring** | `subscriptions`, `notifications`, `sync_logs`, `api_request_logs` |

---

## 3. Migrations & Seeding

* `server/migrations/versions/0001_initial_schema.py`: Enables `vector` extension, creates ENUMs (`user_role_enum`, `reading_status_enum`, `note_type_enum`, `alert_type_enum`), creates all 24 tables, CHECK/UNIQUE/FK constraints, GIN FTS index, and HNSW vector index; cleanly reverses all tables and ENUMs on `downgrade()`.
* `server/migrations/versions/0002_seed_arxiv_taxonomy.py`: Idempotently seeds all 155 official arXiv categories from `database/seeds/arxiv_taxonomy.json` via `app.db.seeds.taxonomy.seed_categories`.
