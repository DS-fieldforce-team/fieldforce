# FieldForce — Field Force Scheduling & Tracking

[![CI](https://github.com/DS-fieldforce-team/fieldforce/actions/workflows/ci.yml/badge.svg)](https://github.com/DS-fieldforce-team/fieldforce/actions/workflows/ci.yml)

Planners assign jobs to field staff; staff carry them out from their phones and record notes, photos and a customer signature; the office watches progress on a live map and dashboard.

DI-322 Web Technologies — Project 3 · Angular + Python FastAPI (hand-written SQL) + MySQL

> **Status:** v1.0.0 released · **Live app:** <https://fieldforce.tail3f9a03.ts.net> ([release notes](https://github.com/DS-fieldforce-team/fieldforce/releases/tag/v1.0.0))

## Quick start (any machine with Docker)

**Prerequisites:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose v2) and Git. Nothing else. On Windows, Docker Desktop uses its WSL 2 backend (the installer offers it) and must be **running** (whale icon in the tray) before you start.

```bash
git clone https://github.com/DS-fieldforce-team/fieldforce.git
cd fieldforce
cp .env.example .env          # Windows PowerShell: copy .env.example .env
```

Open `.env` in an editor and set three values (the others work as they are):

| Variable | Set it to |
|---|---|
| `MYSQL_ROOT_PASSWORD` | a new password of **letters and digits only** (`@ / : #` break `DATABASE_URL`) |
| `DATABASE_URL` | the same password in `mysql+asyncmy://root:<password>@db:3306/fieldforce` |
| `JWT_SECRET` | 32+ random characters; the API refuses to start with the placeholder |

To generate them, in bash or Git Bash:
```bash
openssl rand -hex 16          # password
openssl rand -base64 48       # JWT_SECRET
```
or in Windows PowerShell (no extra tools needed), run each line:
```powershell
$b = New-Object byte[] 16; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ($b | % { $_.ToString('x2') }) -join ''   # password
$b = New-Object byte[] 48; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [Convert]::ToBase64String($b)            # JWT_SECRET
```

Then start everything:
```bash
docker compose up --build        # add -d to get your terminal back; stop with Ctrl+C, or `docker compose down` when using -d
```

The first start downloads images and builds three containers: allow about 5 minutes (5 min 21 s on a Windows laptop with a slow connection); later starts are much faster. It is ready when `docker compose ps` shows `db` and `api` as `healthy` and `web` as `Up`. Then open:

| What | URL |
|---|---|
| Web app (planner + field) | http://localhost |
| Swagger API docs | http://localhost/swagger |
| Health | http://localhost/api/health |

If you changed `WEB_PORT` in `.env`, add it to every address (for example http://localhost:8080). Port 80 is often taken on Windows (for example by IIS); see Troubleshooting.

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

You need [uv](https://docs.astral.sh/uv/) (it downloads Python 3.12 itself) and Node 22 LTS. Do the Quick start `.env` step first.

**Checks.** The same commands CI runs. Only the integration line needs Docker:
```bash
cd backend
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run pytest            # about 20 s; the integration tests are skipped
uv run pytest tests/integration -m integration   # real MySQL in a throwaway container; Docker must be running

cd ../frontend
npm ci
npm run lint
npx prettier --check "src/**/*.{ts,html,scss}"
npm test -- --watch=false
npm run build
```

**Run the API and the app on your machine.** The database container does not publish a port by default, so add the development override that publishes MySQL on `127.0.0.1:3306`, and tell the API where to find it (the `DATABASE_URL` in `.env` points at the Compose name `db`, which only containers can resolve):
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db
cd backend
export DATABASE_URL='mysql+asyncmy://root:<your MYSQL_ROOT_PASSWORD>@127.0.0.1:3306/fieldforce'   # PowerShell: $env:DATABASE_URL = '...'
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
# second terminal
cd frontend && npm start     # http://localhost:4200, proxies /api to the API on port 8000
```
Stop the stack with `docker compose down` (add `-v` to also delete the data).

## Live link

The deployed app runs on an always-on server: **https://fieldforce.&lt;tailnet&gt;.ts.net** _(filled in after deployment)_. Demo logins as above.

Deployment steps, safety rules and stop/remove procedures: [docs/deployment-runbook.md](docs/deployment-runbook.md).

## Phone demo over HTTPS

Phones only allow GPS and camera on HTTPS. With [Tailscale](https://tailscale.com) installed and Funnel enabled for your machine:

```bash
docker compose up -d
tailscale funnel --bg 80      # (use your WEB_PORT if you changed it) prints https://<machine>.<tailnet>.ts.net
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
deploy/      Server scripts and Tailscale configs (see the deployment runbook)
docker-compose.yml        the local stack (db, api, web)
docker-compose.dev.yml    development only: publishes MySQL on 127.0.0.1:3306
docker-compose.prod.yml   server overrides, used only through deploy/ff.sh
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
| Port 80 already in use (on Windows often IIS), or "ports are not available" | Change `WEB_PORT` in `.env`, e.g. `8080`, run `docker compose up -d` again, and open http://localhost:8080 |
| `docker` cannot connect to the Docker daemon (an error about a pipe or socket) | Docker Desktop is not running. Start it, wait for the whale icon to say running, and retry |
| `docker compose up` says "set MYSQL_ROOT_PASSWORD in .env" | `.env` is missing or still has no password. Redo the `.env` step in Quick start |
| `docker compose logs api` shows `Access denied for user 'root'` | The password in `DATABASE_URL` differs from `MYSQL_ROOT_PASSWORD`, or has `@ / : #` in it. The database keeps the password from its first start: after changing `.env` run `docker compose down -v` once (deletes data) |
| `prettier --check` lists dozens of files on Windows | Your clone has Windows (CRLF) line endings. A fresh clone gets LF from `.gitattributes`. In an older clone run `git add --renormalize . && git rm --cached -r -q . && git reset --hard` (commit or stash your work first) |
| `uv run alembic …` says "Can't connect to MySQL server on 'db'" | You are running on your machine, not in Compose. Use the development override and `DATABASE_URL` from "Running parts locally" |
| You log in but are signed straight out on `http://localhost` | The login cookie is `Secure` (`COOKIE_SECURE=true`). Chrome, Edge and Firefox keep it on `localhost`; if your browser does not, set `COOKIE_SECURE=false` in `.env` for local work only, never on the server |
| API restarts, "Unable to connect to MySQL" | Wait — it retries until MySQL is healthy. Check `docker compose logs db` |
| API exits at startup: "JWT_SECRET is missing or too weak" | Set `JWT_SECRET` in `.env` to 32+ random characters (`openssl rand -base64 48`) |
| Logged in but every action says "CSRF_FAILED" | Open the app through one URL only (http://localhost or the Funnel URL); don't mix a LAN IP |
| Suddenly logged out | You probably switched address (localhost ↔ Tailscale ↔ 127.0.0.1) or logged out in another tab. Log in again on the address you're using |
| Phone can't open `http://192.168.x.x` | Intended: the app is bound to localhost. Use the Tailscale HTTPS link |
| Swagger requests return 401 | Use `POST /api/auth/token` (dev only) and paste the token into **Authorize** |

## Team

See [docs/CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md).
