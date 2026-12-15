# System Architecture Overview

> **Status:** Finalized Architecture Specification (Phase 03 — COMPLETE)  
> **Architecture Suite:** See detailed specifications in `docs/architecture/`.

---

## 1. Architectural Style

The platform is a **Modular Monolithic Architecture** combining a React + TypeScript light-theme SPA (`Tailwind CSS` + `shadcn/ui`) with a Python + FastAPI backend organized into **six independent functional engines** and a **centralized arXiv integration gateway**:

1. **Engine 1 — Research Discovery (`app/engines/discovery`)**
2. **Engine 2 — Research Intelligence (`app/engines/intelligence`)**
3. **Engine 3 — Research Analytics (`app/engines/analytics`)**
4. **Engine 4 — Document Intelligence (`app/engines/document`)**
5. **Engine 5 — Research Workspace (`app/engines/workspace`)**
6. **Engine 6 — Research Monitoring (`app/engines/monitoring`)**

---

## 2. Architecture Document Index (`docs/architecture/`)

| Document | Scope |
|---|---|
| [SYSTEM_ARCHITECTURE.md](architecture/SYSTEM_ARCHITECTURE.md) | System topology, layer responsibilities, Phase 02 mitigations, Mermaid C4 diagram |
| [DATA_FLOW.md](architecture/DATA_FLOW.md) | Synchronous & asynchronous flows, singleflight + 3s throttle, OAI/embedding pipeline, RSS alerts, cache TTLs & circuit breaker |
| [MODULE_ARCHITECTURE.md](architecture/MODULE_ARCHITECTURE.md) | Responsibilities, dependencies, interfaces, data ownership, and failure handling for every gateway module and all 6 engines |
| [API_CONTRACT.md](architecture/API_CONTRACT.md) | Complete `/api/v1` REST contract, canonical DTOs, provenance schemas, and unified JSON error envelope |
| [SECURITY_ARCHITECTURE.md](architecture/SECURITY_ARCHITECTURE.md) | Argon2id + JWT/HttpOnly refresh rotation, student/admin isolation, `defusedxml` XXE defense, license-aware PDF streaming |
| [FRONTEND_ARCHITECTURE.md](architecture/FRONTEND_ARCHITECTURE.md) | Light academic design system, 18-page route hierarchy, TanStack Query + Zustand + URL state management |
| [DEPLOYMENT_ARCHITECTURE.md](architecture/DEPLOYMENT_ARCHITECTURE.md) | Docker Compose local stack, Vercel + persistent backend production topology, env vars, health probes & CI gates |
