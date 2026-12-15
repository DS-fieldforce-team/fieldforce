# CLAUDE.md — FieldForce

Field staff scheduling and tracking. Angular + FastAPI (hand-written SQL) + MySQL.

## 1. Read first
- **[docs/coding-standards.md](docs/coding-standards.md) — follow it for every change**, including its self-review list (§6).
- [docs/technical-design.md](docs/technical-design.md) — layering and security rules.
- [docs/api-contract.md](docs/api-contract.md) — endpoints and shapes.
- [docs/specification.md](docs/specification.md) §5–6 — data model and job state machine.
- [docs/project-management.md](docs/project-management.md) §6 — who owns what, and who waits for whom.
- [CONTRIBUTING.md](CONTRIBUTING.md) — branches, commits, pull requests.
- **Building a screen:** open its picture in [docs/diagrams/wireframes/](docs/diagrams/wireframes/) (list in [docs/diagrams/README.md](docs/diagrams/README.md)) and match it. Style rules: [docs/ui-design-system.md](docs/ui-design-system.md). Logos and icons: [docs/brand/](docs/brand/README.md).

## 2. Rules
- One issue = one branch = one PR. Conventional Commit messages.
- SQL only in `backend/app/repositories/` (and migrations). No ORM. Bound parameters only.
- Never edit a merged migration; add a new one.
- The frontend calls relative `/api/...` URLs only.
- Never commit `.env`, `private/` or `*.local.md`.
- No AI co-author or "generated with" lines in commits or pull requests.
- Push or open a pull request only when the person asks.

## 3. Commands
Backend (from `backend/`):
```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run pytest
```
Frontend (from `frontend/`):
```bash
npm ci
npm run lint
npx prettier --check "src/**/*.{ts,html,scss}"
npm test -- --watch=false
npm run build
```
Whole app (from the repo root, after `cp .env.example .env` and setting `JWT_SECRET`):
```bash
docker compose up --build
```
