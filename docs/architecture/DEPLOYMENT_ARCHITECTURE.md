# Deployment & Infrastructure Architecture

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-07

---

## 1. Local Development Topology (`docker-compose.yml`)

```mermaid
flowchart LR
    Dev["Developer Browser\nhttp://localhost:5173"] --> FE["frontend container\n(Vite Dev Server)"]
    FE -->|"/api/v1 proxy"| BE["backend container\n(FastAPI + Uvicorn)"]
    BE --> PG[("postgres container\nPostgreSQL 16 + pgvector")]
    BE --> Redis[("redis container\nRedis 7")]
    Worker["celery_worker container\n(Embeddings, Sync, Alerts)"] --> PG & Redis
    Beat["celery_beat container\n(Daily RSS & OAI Scheduler)"] --> Redis
```

---

## 2. Production Deployment Topology

```mermaid
flowchart TD
    User["Students & Researchers"] -->|"HTTPS"| Vercel["Vercel Edge CDN\n(Static React + Vite Bundle)"]
    Vercel -->|"/api/v1 HTTPS"| Proxy["Reverse Proxy / TLS\n(Nginx / Caddy / Cloud LB)"]
    Proxy --> API["Persistent Backend Host\n(Gunicorn + Uvicorn FastAPI Workers)"]
    API --> PG[("Managed PostgreSQL + pgvector\n(Daily Snapshots + TLS)")]
    API --> Redis[("Managed Redis 7\n(AOF Persistence · Cache · Throttle Lock)")]
    API --> Worker["Celery Workers & Beat\n(Dedicated ML/Sync Process)"]
    Worker --> PG & Redis
    API & Worker -->|"Single Global 3s Rate Limiter"| ArXiv["Official arXiv Services"]
```

* **Critical Deployment Invariant (`DEC-005`):** Even if multiple FastAPI Uvicorn workers run behind Gunicorn, **all** workers and Celery processes share the **single Redis instance** holding `rl:arxiv:lock` and `rl:arxiv:last_call`, guaranteeing the global $\le 1\text{ req / 3s}$ arXiv limit across the entire deployment.

---

## 3. Environment Configuration & Secret Separation

| Variable | Scope | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | Frontend (Public) | Backend API base URL only — zero secrets in frontend builds |
| `DATABASE_URL` | Backend / Celery | Async PostgreSQL connection string (`postgresql+asyncpg://...`) |
| `REDIS_URL` | Backend / Celery | Cache, rate limiter, singleflight & Celery broker |
| `JWT_SECRET_KEY` | Backend | Signing key for short-lived access tokens |
| `ARXIV_USER_AGENT` | Backend / Celery | Polite identification header for arXiv API requests |
| `ARXIV_MIN_INTERVAL_SECONDS` | Backend / Celery | Default `3.0` (enforced minimum floor `3.0`) |
| `AI_ENABLED` / `LLM_API_KEY` | Backend (Optional) | Disabled (`false`) by default; enables opt-in AI layer only when configured |

---

## 4. Health Probes, Observability & CI/CD Quality Gates

* **Liveness (`/health`):** Returns `200 OK` if FastAPI event loop is responsive.
* **Readiness (`/health/ready`):** Executes `SELECT 1` on PostgreSQL/`pgvector`, `PING` on Redis, inspects Celery worker heartbeat, and reports arXiv circuit-breaker state (`closed` | `half_open` | `open`).
* **Structured Logs:** JSON logs with `timestamp`, `level`, `request_id`, `engine`, `arxiv_latency_ms`, `throttle_wait_ms`, `cache_hit`.
* **CI Verification Pipeline:** `ruff` (lint) + `mypy` (type-check) + `pytest` (unit & integration with mocked arXiv XML fixtures) + `tsc --noEmit` + `vitest` + `vite build` + `playwright` E2E checks.
