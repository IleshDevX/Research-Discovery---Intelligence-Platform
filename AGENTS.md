# MASTER PROJECT DEVELOPMENT INSTRUCTION

Act as a Senior Software Architect, Full-Stack Engineer, AI/ML Engineer, Database Engineer, UI/UX Designer, Security Engineer, and QA Engineer.

We are building a production-grade **Research Discovery & Intelligence Platform** from scratch.

## Project Objective

Build a comprehensive academic research platform that enables students and researchers to discover existing research papers, explore research topics, identify related literature, analyze research trends, compare papers, organize literature reviews, and investigate potential research gaps.

## Technology Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui
- **Backend:** Python, FastAPI
- **Database:** PostgreSQL, SQLAlchemy, Alembic
- **Vector Search:** pgvector, Sentence Transformers
- **Caching:** Redis
- **Background Processing:** Celery
- **Research Data:** arXiv Query API, OAI-PMH, RSS
- **Analytics:** Pandas, Scikit-learn, NetworkX, Recharts
- **Document Processing:** PyMuPDF, PDF.js
- **Testing:** Pytest, Vitest, Playwright
- **Infrastructure:** Docker

## Mandatory Development Rules

1. Use arXiv as the only external research paper data source.
2. Follow official arXiv API documentation and usage policies.
3. Use a modular monolithic architecture with independent functional modules (6 engines: Discovery, Intelligence, Analytics, Document, Workspace, Monitoring).
4. All external research data requests must pass through backend-controlled integration services.
5. Never expose API credentials, database credentials, or secrets to the frontend.
6. Never generate fabricated research papers, authors, citations, DOI values, or analytics.
7. Clearly distinguish arXiv metadata from application-generated intelligence.
8. The core research discovery functionality must work without an LLM.
9. Maintain a professional academic light theme only.
10. Every implemented button, form, filter, and navigation element must be functional.
11. Do not leave unfinished functionality disguised as completed functionality.
12. Mock data is permitted only in isolated development and test environments.
13. Preserve all previously implemented and tested functionality.
14. Inspect the existing codebase before making changes.
15. Do not introduce unnecessary dependencies or duplicate modules.
16. Apply security, privacy, accessibility, and input validation from the beginning.
17. Respect paper-specific copyright and licensing restrictions.
18. Maintain source provenance for all research-derived information.
19. Execute only the currently requested development phase (30-phase progressive roadmap across Versions 1.0–3.0).
20. Never automatically proceed to the next phase.

## Phase Execution Protocol

For every phase:

1. Read `AGENTS.md` and existing project documentation.
2. Inspect the current repository and previous phase reports.
3. Verify that prerequisite phases are complete.
4. Identify existing errors, dependencies, and implementation conflicts.
5. Prepare a phase-specific implementation plan.
6. Implement the requested functionality.
7. Write appropriate automated tests.
8. Run relevant unit, integration, regression, lint, type-check, and build checks.
9. Fix failures introduced by the current phase.
10. Update documentation and project progress.
11. Generate a phase completion report.

Maintain the following files:

- `AGENTS.md`
- `README.md`
- `docs/PROJECT_PROGRESS.md`
- `docs/ARCHITECTURE.md`
- `docs/DECISION_LOG.md`
- `docs/KNOWN_ISSUES.md`
- `docs/phase_reports/PXX_REPORT.md`

## Mandatory Phase Completion Report

Every report must include:

- Phase number and name
- Implementation objectives
- Completed functionalities
- Created files
- Modified files
- Database changes
- API endpoints added or modified
- Tests executed
- Actual test results
- Identified errors
- Fixed errors
- Remaining limitations
- Security considerations
- Acceptance criteria verification
- Phase status: `COMPLETE`, `PARTIAL`, `BLOCKED`, or `FAILED`
- Readiness for the next phase

Never claim that a test passed unless it was actually executed successfully.
