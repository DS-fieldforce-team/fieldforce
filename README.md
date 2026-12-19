# FieldForce — Field Force Scheduling & Tracking

[![CI](https://github.com/DS-fieldforce-team/fieldforce/actions/workflows/ci.yml/badge.svg)](https://github.com/DS-fieldforce-team/fieldforce/actions/workflows/ci.yml)

Planners assign jobs to field staff; staff carry them out from their phones and record notes, photos and a customer signature; the office watches progress on a live map and dashboard.

DI-322 Web Technologies — Project 3 · Angular + Python FastAPI (hand-written SQL) + MySQL

> **Status:** in development — sections marked _(TBD)_ are completed during M3 Release.

## Quick start (any machine with Docker)

**Prerequisites:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose v2) and Git. Nothing else.

```bash
git clone https://github.com/DS-fieldforce-team/fieldforce.git
cd fieldforce
cp .env.example .env          # Windows PowerShell: copy .env.example .env
# edit .env: set MYSQL_ROOT_PASSWORD, DATABASE_URL password and JWT_SECRET (32+ random characters)
docker compose up --build
```

First start takes a few minutes. Then open:

| What | URL |
|---|---|
| Web app (planner + field) | http://localhost |
| Swagger API docs | http://localhost/swagger |
| Health | http://localhost/api/health |

### How the database is created
You do not create it by hand. The `db` container creates an empty `fieldforce` database, then the API container runs `alembic upgrade head` on startup, which applies the versioned raw-SQL migrations in `backend/migrations/versions/`, including demo seed data.

Reset everything (deletes all data): `docker compose down -v && docker compose up --build`

### Demo logins _(seeded)_

| Role | Email | Password |
|---|---|---|
| Admin | admin@fieldforce.test | Demo@12345 |
| Planner | planner@fieldforce.test | Demo@12345 |
| Field staff | usman@fieldforce.test | Demo@12345 |

## Running parts locally (for development)

```bash
# database only
docker compose up -d db
# API  (needs Python 3.12 and uv: https://docs.astral.sh/uv/)
cd backend && uv sync && uv run alembic upgrade head && uv run uvicorn app.main:app --reload --port 8000
# Unit/security tests and lint
cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check .
# Real-MySQL integration tests (requires Docker)
cd backend && uv run pytest tests/integration -m integration
# Frontend (needs Node 22 LTS)
cd frontend && npm ci && npm start     # http://localhost:4200, proxies /api to the API
```

## Live link

The deployed app runs on an always-on server: **https://fieldforce.&lt;tailnet&gt;.ts.net** _(filled in after deployment)_ _(filled in after deployment)_. Demo logins as above.

Deployment steps, safety rules and stop/remove procedures: [docs/deployment-runbook.md](docs/deployment-runbook.md).

## Phone demo over HTTPS

Phones only allow GPS and camera on HTTPS. With [Tailscale](https://tailscale.com) installed and Funnel enabled for your machine:

```bash
docker compose up -d
tailscale funnel --bg 80      # prints https://<machine>.<tailnet>.ts.net
tailscale funnel reset        # stop sharing (laptop only; the server uses its own Tailscale container, see ADR-0007)
```

**Which address to use**
- Laptop, everyday coding: `http://localhost` (or `http://localhost:4200` with `npm start`). Faster, works offline, and stays private.
- Phone: always the `https://….ts.net` link. **Never** `http://192.168.x.x` over Wi-Fi: the login cookie isn't saved and GPS and camera are blocked on plain HTTP.
- Demo: the Tailscale link on every device.
- `localhost` and the Tailscale link can be open at the same time; log in once in each. Logging out in one signs you out of all of them (by design).
- Funnel makes the app public to anyone with the link, so stop it (`tailscale funnel reset`) when you're done.

## Repository layout

```
backend/     FastAPI API (routes / services / repositories / domain) + Alembic migrations + tests
frontend/    Angular app (planner web + field mobile, PWA)
docs/        PRD, specification, technical design, API contract, ADRs, diagrams
scripts/     GitHub bootstrap (labels, milestones, backlog)
.github/     CI, CodeQL, Dependabot, issue & PR templates
docker-compose.yml
```

## Documentation

| Document | Purpose |
|---|---|
| [Specification](docs/specification.md) | Scope, data model, state diagram, screens, privacy/offline/concurrency answers |
| [PRD](docs/PRD.md) | Problem, personas, user stories, milestones |
| [Technical design](docs/technical-design.md) | Architecture, layering, security, error handling |
| [API contract](docs/api-contract.md) | Endpoints (live version: `/swagger`) |
| [ADRs](docs/adr/) | Why we made each key decision (incl. ADR-0008: FastAPI, approved by the teacher) |
| [Architecture diagram](docs/diagrams/architecture.png) | Containers, API layers, security and data flow |
| [ERD](docs/diagrams/erd.png) · [Job state diagram](docs/diagrams/job-state.png) | The database as built, and every allowed job status change |
| [Deployment runbook](docs/deployment-runbook.md) | Server setup, deploys, safety rules, rollback, stopping |
| [Live demo backup](docs/demo-backup.md) | Lead laptop with Compose + Funnel: checklist, phone test, fallbacks, reset |
| [Contributing](CONTRIBUTING.md) | Branches, commits, PRs, Definition of Done |
| [Contribution statement](docs/CONTRIBUTIONS.md) | Who built what |

## Troubleshooting

| Problem | Fix |
|---|---|
| Port 80 already in use | Change `WEB_PORT` in `.env`, e.g. `8080`, and open http://localhost:8080 |
| API restarts, "Unable to connect to MySQL" | Wait — it retries until MySQL is healthy. Check `docker compose logs db` |
| API exits at startup: "JWT_SECRET is missing or too weak" | Set `JWT_SECRET` in `.env` to 32+ random characters (`openssl rand -base64 48`) |
| Logged in but every action says "CSRF_FAILED" | Open the app through one URL only (http://localhost or the Funnel URL); don't mix a LAN IP |
| Suddenly logged out | You probably switched address (localhost ↔ Tailscale ↔ 127.0.0.1) or logged out in another tab. Log in again on the address you're using |
| Phone can't open `http://192.168.x.x` | Intended: the app is bound to localhost. Use the Tailscale HTTPS link |
| Swagger requests return 401 | Use `POST /api/auth/token` (dev only) and paste the token into **Authorize** |

## Team

See [docs/CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md).
