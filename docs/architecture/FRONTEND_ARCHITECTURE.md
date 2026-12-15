# Frontend Architecture — 18-Page Academic Light-Theme SPA

> **Phase:** 03 — System Architecture Design  
> **Document ID:** ARCH-06  
> **Stack:** React 18 · TypeScript · Vite · Tailwind CSS · `shadcn/ui` · `Recharts` · `PDF.js`

---

## 1. Visual Design System (Academic Light Theme Only)

* **Color Tokens:**
  * Canvas Background: `#F8FAFC` (Slate-50)
  * Card / Surface: `#FFFFFF` with `#E2E8F0` hairline borders
  * Primary Ink: `#0F172A` (Slate-900); Secondary Ink: `#475569` (Slate-600)
  * Academic Primary Accent: `#1D4ED8` (Cobalt-700)
  * Provenance Badges: Native arXiv (`#ECFDF5` / `#047857`), Dataset Filter (`#EFF6FF` / `#1D4ED8`), AI-Generated (`#FFFBEB` / `#B45309`)
* **Typography:** `Inter` (UI & controls), `Source Serif 4` (abstracts & reading notes), `JetBrains Mono` (arXiv IDs, raw queries, BibTeX/RIS).
* **UX Invariants:** Every page provides skeleton loaders, structured empty states, recoverable error banners, WCAG 2.1 AA keyboard navigation, responsive breakpoints (`Desktop >=1280px`, `Tablet 768–1279px`, `Mobile 360–767px`), and an explicit **arXiv Attribution Footer**.

---

## 2. Navigation Hierarchy & Complete 18-Page Route Map

```mermaid
flowchart TD
    Shell["AppShell (TopNav + Collapsible Workspace Rail + AttributionFooter)"]
    Shell --> Discovery["Discovery Group\n/ · /search · /search/advanced\n/papers/:arxivId · /explore/categories · /explore/authors"]
    Shell --> Intelligence["Intelligence & Analytics Group\n/explore/topics · /recommendations · /analytics"]
    Shell --> Workspace["Document & Workspace Group\n/workspace/:arxivId · /compare · /library · /reviews · /citations"]
    Shell --> UserSys["User & System Group\n/dashboard · /alerts · /settings · /about"]
```

| # | Route | Page Component | Primary Data Dependencies |
|---|---|---|---|
| 1 | `/` | `HomePage` | Recent RSS papers, quick search dispatch, domain chips |
| 2 | `/search` | `ResearchSearchPage` | `GET /papers/search`, collapsible filter rail (`Native` vs `Dataset` badges), compare selection store |
| 3 | `/search/advanced` | `AdvancedSearchPage` | `POST /papers/advanced-search`, AST builder state, raw query preview |
| 4 | `/explore/topics` | `TopicExplorerPage` | `POST /topics/explore`, `POST /topics/gaps` |
| 5 | `/papers/:arxivId` | `PaperDetailsPage` | `GET /papers/{id}`, `/versions`, `/similar`, `POST /citations/generate` |
| 6 | `/workspace/:arxivId` | `ReadingWorkspacePage` | `PDF.js` + `/pdf-stream`, `/notes` (notes/highlights/bookmarks), reading progress, optional AI Q&A |
| 7 | `/compare` | `PaperComparisonPage` | `POST /papers/compare` (2–5 selected papers from Zustand compare tray) |
| 8 | `/analytics` | `ResearchAnalyticsPage` | `GET /analytics/trends`, `/categories`, `/keywords` + `Recharts` + mandatory Provenance Banner |
| 9 | `/explore/categories` | `CategoryExplorerPage` | `GET /categories`, `GET /papers/recent` |
| 10 | `/explore/authors` | `AuthorExplorerPage` | `GET /authors/search` + disambiguation banner |
| 11 | `/recommendations` | `RecommendationsPage` | `GET /recommendations/personalized`, `/papers/{id}/similar` |
| 12 | `/library` | `PersonalLibraryPage` | `GET /library`, `/collections`, reading status filters, search/reading history |
| 13 | `/reviews` & `/reviews/:id` | `LiteratureReviewPage` | `GET/POST/PATCH /reviews`, `POST /exports` (CSV/XLSX/PDF) |
| 14 | `/citations` | `CitationGeneratorPage` | `POST /citations/generate` (7 formats + missing-metadata warnings) |
| 15 | `/alerts` | `ResearchAlertsPage` | `GET/POST/DELETE /subscriptions`, `GET /notifications` |
| 16 | `/dashboard` | `UserDashboardPage` | Library progress summary, active reviews, recent searches, unread alerts |
| 17 | `/settings` | `SettingsPage` | `GET/PATCH /users/me` (interests, defaults, AI opt-in toggle) |
| 18 | `/about` | `AboutPlatformPage` | Capability matrix, rate-limit transparency, arXiv attribution |

---

## 3. Frontend State Management Strategy

| State Category | Tooling | Ownership & Persistence |
|---|---|---|
| **Server / Async Cache State** | **TanStack Query (React Query)** | Search results, paper details, versions, analytics, library lists, notifications (automatic stale-while-revalidate, retry suppression on `4xx`, optimistic note/bookmark updates). |
| **Auth Session State** | **React AuthContext + Memory Token** | Holds short-lived JWT `access_token` in JS memory; Axios/Fetch interceptor transparently calls `POST /auth/refresh` on `401` using HTTP-only cookie. |
| **Client Workspace / UI State** | **Zustand** | Active comparison tray (`2..5` `arxiv_id`s), filter sidebar collapse state, PDF reader zoom/fullscreen mode, citation batch selection. |
| **URL Query State** | **React Router `useSearchParams`** | Search query, active filters, page number, `sortBy`, `sortOrder` — ensuring every search result view is shareable and bookmarkable. |
