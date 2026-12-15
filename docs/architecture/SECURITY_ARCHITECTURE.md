# Security, Privacy & Data Isolation Architecture

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-05

---

## 1. Authentication & Session Lifecycle

```mermaid
sequenceDiagram
    participant SPA as "React SPA"
    participant Auth as "FastAPI Auth Service"
    participant DB as "PostgreSQL (users, refresh_tokens)"

    SPA->>Auth: "POST /api/v1/auth/login (email, password)"
    Auth->>DB: "Lookup user + verify Argon2id hash"
    Auth->>DB: "Store SHA-256(refresh_token) + expires_at"
    Auth-->>SPA: "200 OK { access_token (JWT, 15m) } + Set-Cookie: refresh_token (HttpOnly, SameSite=Lax, Secure)"
    
    Note over SPA,Auth: "On 401 Access Token Expired:"
    SPA->>Auth: "POST /api/v1/auth/refresh (sends HttpOnly cookie)"
    Auth->>DB: "Verify non-revoked token hash -> Rotate (revoke old, issue new)"
    Auth-->>SPA: "200 OK { new access_token } + rotated cookie"
```

* **Password Hashing:** `Argon2id` (`argon2-cffi`) with per-user cryptographic salt.
* **JWT Access Tokens:** Signed (`HS256` or `RS256` via backend-only secret key), `15 min` lifetime, claims `sub` (`user_id`), `role` (`student` | `admin`), `exp`, `jti`. Stored in memory on the frontend (never `localStorage`) to eliminate persistent XSS token theft.
* **Refresh Tokens:** `7-day` opaque cryptographic token stored only in an `HttpOnly`, `SameSite=Lax`, `Secure` cookie; hashed (`SHA-256`) in `refresh_tokens` with rotation & revocation on logout or reuse detection.

---

## 2. Authorization, User Data Isolation & Admin Access

| Role / Context | Permitted Capabilities | Isolation Enforcement |
|---|---|---|
| **Anonymous Visitor** | Browse Home, Search, Advanced Search, Paper Details, Category/Author/Topic Explorers, Analytics, Citation formatting (by `arxiv_id`), About. | Cannot access `/library`, `/workspace/*` write APIs, `/reviews`, `/alerts`, `/dashboard`, or `/admin/*` (`401 Unauthorized`). |
| **Authenticated User (`role="student"`)** | All discovery tools + Personal Library, Collections, Notes/Highlights/Bookmarks, Reading Progress, PDF Stream, Literature Reviews, Exports, Alerts, Settings, Optional AI features (if opted in). | Every repository query filters strictly by `WHERE user_id = :current_user_id`. Accessing another user's UUID returns `403`/`404` (IDOR prevention). |
| **Administrator (`role="admin"`)** | Operational monitoring endpoints (`/api/v1/admin/monitoring`: `sync_logs`, `api_request_logs`, circuit breaker status, manual OAI/RSS sync trigger). | Protected by `require_admin` dependency (`current_user.role == "admin"`). Admins **never** inspect or expose users' private notes/passwords. |

---

## 3. Input Validation, XML Hardening & Secrets Protection

1. **XML External Entity (XXE) & Billion-Laughs Defense:** `app/integrations/arxiv/parser.py` exclusively uses `defusedxml` for Atom, OAI-PMH, and RSS parsing (`forbid_dtd=True`, `forbid_entities=True`, `forbid_external=True`).
2. **Pydantic v2 Boundary Validation:** Every query param, AST node, arXiv ID regex (`^([a-z\-]+(\.[A-Z]{2})?/\d{7}|\d{4}\.\d{4,5})(v\d+)?$`), pagination bound, and export format is validated before entering engine logic.
3. **SQL Injection & XSS:** Parameterized SQLAlchemy ORM queries only; React auto-escaping + strict sanitization of rendered HTML/markdown notes; Content-Security-Policy (`CSP`) headers blocking inline scripts.
4. **Zero Secret Exposure:** `.env` variables (`DATABASE_URL`, `REDIS_URL`, `JWT_SECRET_KEY`, optional `GROQ_API_KEY`) live strictly in backend runtime environments. Frontend receives only `VITE_API_BASE_URL`.
5. **Client Abuse Rate Limiting:** Redis sliding-window rate limits per IP/user on `/auth/*` (brute-force protection), `/papers/search`, and `/papers/ask` (AI cost/abuse control).

---

## 4. Document Licensing & Privacy Compliance

* **Ephemeral PDF Streaming:** `/api/v1/papers/{id}/pdf-stream` verifies user authentication, inspects `papers.license_uri`, sets `Cache-Control: no-store, private`, and streams bytes without writing public files to disk. Papers with restrictive licensing redirect/link directly to `https://arxiv.org/pdf/<id>`.
* **Ephemeral Text Extraction:** `PyMuPDF` extracts text in memory only when explicitly requested by an authenticated user for comparison or grounded Q&A.
