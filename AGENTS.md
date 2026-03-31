# AGENTS.md

## 1. Project Overview
- Monorepo for a collaborative data IDE MVP: notebook editing, SQL/Python/R execution, realtime collaboration, and AI suggestions/autocomplete.
- Priority is demo-stable behavior with strict API compatibility and safe fallback modes.
- Source of truth docs: `README.md`, `backend/README.md`, `docs/ARCHITECTURE.md`, `docs/API_CONTRACTS.md`.

## 2. Tech Stack
- Languages: Python 3.11+, TypeScript (strict), SQL (PostgreSQL).
- Frameworks: FastAPI, SQLAlchemy, Alembic, React 18, Vite.
- Infrastructure: Docker Compose (`postgres`, `backend`, `frontend`), REST + WebSocket.
- Key libs:
  - Backend: `psycopg`, `pydantic-settings`, `pycrdt-websocket`, `httpx`, `PyJWT`
  - Frontend: `@monaco-editor/react`, `yjs`, `y-websocket`, `react-router-dom`, `i18next`

## 3. Repository Structure
- `backend/app/api`: routers and dependency injection.
- `backend/app/services`: business/use-case logic.
- `backend/app/repositories`: DB queries and transactions.
- `backend/app/models`: ORM entities.
- `backend/app/schemas`: API DTOs and serializers.
- `backend/app/realtime`: websocket hub/events.
- `backend/alembic`: migrations.
- `backend/tests`: backend tests.
- `frontend/src/api`: backend client layer.
- `frontend/src/hooks`: state and side-effect orchestration.
- `frontend/src/components`, `frontend/src/pages`: UI.

## 4. Development Commands
- Install dependencies:
  - Backend (PowerShell):
    - `cd backend`
    - `python -m venv .venv`
    - `.venv\Scripts\activate`
    - `pip install -r requirements.txt`
  - Frontend: `cd frontend && npm ci`
- Run dev:
  - Full stack: `docker compose up --build`
  - Backend only: `cd backend && alembic upgrade head && python -m app.scripts.demo_seed && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`
  - Frontend only: `cd frontend && npm run dev`
- Validate:
  - Backend tests: `cd backend && pytest`
  - Frontend typecheck: `cd frontend && npm run typecheck`

## 5. Architecture Rules
- Mandatory backend flow: `api -> services -> repositories -> models/db`.
- API routers MUST NOT contain business logic or direct SQLAlchemy query code.
- Services MUST enforce access-control and domain invariants before writes.
- Repositories MUST own persistence and transaction boundaries (`commit`, `refresh`, `delete`).
- API request/response shapes MUST be defined in `backend/app/schemas`.
- Existing REST and WS contracts in `docs/API_CONTRACTS.md` are stable and MUST remain backward-compatible.
- Realtime boundary is fixed:
  - `/ws/notebooks/{id}` for metadata events.
  - `/ws/yjs/notebook-{id}` for collaborative source sync.
- AI provider selection MUST stay env-driven via `backend/app/core/ai_config.py` (`AI_PROVIDER`, `OLLAMA_*`).

## 6. Coding Standards
- Keep diffs minimal and localized; do not rewrite unrelated code.
- Python:
  - Type hints required on new/changed public functions.
  - Use snake_case for functions/vars, PascalCase for classes.
  - Raise explicit `HTTPException` with correct status codes for domain errors.
- TypeScript:
  - Keep strict typing; avoid `any` unless unavoidable and justified inline.
  - Keep API calls in `src/api`; do not fetch directly inside UI components.
  - Hooks manage data/state effects; components focus on rendering.
- Error handling:
  - Return user-safe messages.
  - Never expose stack traces or raw internal errors in API/UI payloads.

## 7. Testing Requirements
- Framework: pytest (`backend/tests`).
- Any behavior change MUST include tests or updated tests.
- Endpoint changes MUST include API-level coverage (FastAPI `TestClient`).
- Service/repository changes MUST cover success and failure paths.
- Minimum verification before finalizing:
  - Run `pytest` for backend changes.
  - Run `npm run typecheck` for frontend changes.

## 8. Rules for AI Agents
- MUST preserve public API, auth semantics, websocket event shapes, and demo seed behavior unless task explicitly requires change.
- MUST NOT perform large refactors, file moves, or naming churn without explicit request.
- MUST reuse existing patterns and modules before adding abstractions.
- MUST update relevant docs in the same change when contracts/env behavior changes.
- MUST keep patches reviewable: one logical change per commit/PR.

## 9. Safety Constraints
- MUST NOT edit committed migration files in `backend/alembic/versions`.
- MUST NOT change production/security defaults (JWT, auth, access checks, CORS semantics) unless explicitly requested.
- MUST NOT introduce new frameworks, ORMs, state managers, or package managers.
- MUST NOT commit generated build outputs (for example `frontend/dist`) unless explicitly requested.
- MUST NOT bypass authorization checks in API, services, or websocket paths.

## 10. Contribution Workflow
- Implement features as narrow vertical slices: schema -> repository -> service -> API -> frontend (only affected layers).
- Keep changes scoped, atomic, and reversible.
- Run relevant validation commands before handing off.
- If API/env/contracts change, update `docs/API_CONTRACTS.md` and/or `docs/ARCHITECTURE.md` in the same change.
