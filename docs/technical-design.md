# Technical Design — FieldForce

> How the system is built. Every member should read §1–§4 before writing code. Each section names its owner so you know who to ask (and who explains it in the viva).
> **Stack change (14 Dec 2026):** the course teacher approved Python FastAPI instead of .NET for the backend, with hand-written SQL kept in the spirit of the Dapper requirement. See [ADR-0008](adr/0008-fastapi-instead-of-dotnet.md).

---

## 1. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Frontend | **Angular** (current stable, standalone components, signals) + **Angular Material** | PWA via `@angular/pwa`; map with **Leaflet** + OpenStreetMap; signature with **signature_pad** |
| Backend | **Python 3.12 + FastAPI**, served by **Uvicorn** | Routers, not one big file (clear layering for the viva) |
| Data access | **SQLAlchemy 2 Core** (async) with **hand-written SQL via `text()`** + **asyncmy** driver | **No ORM models, no `session.query`** — we write every query, like Dapper |
| Validation / DTOs | **Pydantic v2** | Request/response models; errors returned as field-level 400s |
| Database | **MySQL 8.4 LTS** | Schema in versioned migrations (raw SQL), applied by **Alembic** on startup |
| Auth | JWT (**PyJWT**) in an **HttpOnly cookie** + CSRF double-submit, **bcrypt** hashes, `token_version` revocation | See §6 and ADR-0003 |
| Settings | **pydantic-settings** | Reads env vars, validates them at startup |
| Rate limiting | **slowapi** | Login and password reset |
| Background jobs | **APScheduler** (AsyncIOScheduler, in-process) | Duty auto-close, ping retention |
| Logging | **structlog** (JSON in production, console in development) | Own pure-ASGI correlation-id middleware in `core/logging.py` |
| API docs | FastAPI's built-in **Swagger UI** at `/swagger` | Generated from the code and Pydantic models |
| Tests | **pytest** + **pytest-asyncio** + **httpx** `AsyncClient`; **testcontainers** (P2); Angular test runner | |
| Lint / format | **Ruff** (lint + format) ; **mypy** (type check, non-blocking) | |
| Packaging | **Docker Compose**: `db`, `api`, `web` (nginx) | One command to run |
| CI | **GitHub Actions** | Lint + test + build on every PR |
| Demo access | **Tailscale Funnel** | Public HTTPS URL for the phone demo |

> Pin exact versions in M0 (`backend/pyproject.toml` + lock file via **uv**, `frontend/package.json`) and do not upgrade during the project.

## 2. Architecture

```
 Phone / Browser  ──HTTPS──►  Tailscale Funnel (demo only)
                                    │
                                    ▼
                    ┌──────────── web (nginx) ────────────┐
                    │  /          → Angular static build  │
                    │  /api/*     → proxy to api:8000     │
                    │  /swagger   → proxy to api:8000     │
                    └──────────────────┬──────────────────┘
                                       ▼
   ┌──────────────────────── api (FastAPI + Uvicorn) ────────────────────┐
   │ Middleware: CorrelationId + request log → exception handlers         │
   │             → rate limiter (slowapi)                                 │
   │ Dependencies (per route): get_current_user → require_role → csrf     │
   │ Routers   (HTTP only: validate input, call a service, return model)  │
   │ Services  (business rules, JobStateMachine, transactions)            │
   │ Repositories (hand-written SQL via SQLAlchemy Core text())           │
   │ Scheduler: duty auto-close, ping retention (APScheduler)             │
   └───────────────┬───────────────────────────────┬─────────────────────┘
                   ▼                               ▼
            db (MySQL 8.4)                 /data/uploads (volume)
```

Single origin (`web` proxies `/api`) → **no CORS** in production, one Tailscale port.

**Address guard-rails (enforced, not just documented):**
| Risk | Prevented by |
|---|---|
| Frontend calls the API by full URL (cookie + CSRF header not sent) | `apiBaseUrl = '/api'`; ESLint rule and a CI step reject `http://localhost` / `http://127.0.0.1` in `frontend/src`; the API adds **no CORS middleware**, so a cross-origin call fails on the first try instead of half-working |
| Phone opens the app over a Wi-Fi IP on plain HTTP | Docker publishes `web` on **127.0.0.1 only** and `ng serve` binds to localhost, so a Wi-Fi IP doesn't load at all (Tailscale Funnel still works because it forwards to localhost); if the app is ever opened insecurely, the field app checks `window.isSecureContext` and shows a "use the HTTPS link" warning instead of failing silently |

The architecture picture for submission: ![Architecture](diagrams/architecture.png)
Source: `docs/diagrams/architecture.drawio` (open in draw.io or the VS Code Draw.io extension; re-export the PNG after edits).

## 3. Backend structure

```
backend/
├── pyproject.toml            # dependencies, ruff, pytest, mypy config (managed with uv)
├── alembic.ini
├── migrations/
│   ├── env.py
│   └── versions/             # 0001_initial_schema.py, 0002_seed_data.py … each runs raw SQL
├── app/
│   ├── main.py               # create_app(): middleware, routers, exception handlers, scheduler
│   ├── core/                 # config.py (settings), security.py (JWT, bcrypt), csrf.py,
│   │                         # logging.py, errors.py (exception → ProblemDetails)
│   ├── api/
│   │   ├── deps.py           # get_db, get_current_user, require_role(...), verify_csrf
│   │   └── routes/           # auth.py, users.py, customers.py, sites.py, jobs.py,
│   │                         # reports.py, duty.py, locations.py, dashboard.py, health.py
│   ├── schemas/              # Pydantic request/response models (the API contract)
│   ├── services/             # job_service.py, job_state_machine.py, duty_service.py …
│   ├── repositories/         # base.py (Protocols = interfaces) + sql_*.py (SQL implementations)
│   ├── domain/               # enums (JobStatus, Role), exceptions (NotFound, InvalidTransition …)
│   ├── db/                   # engine.py (async engine), unit_of_work.py (transactions)
│   ├── storage/              # file_storage.py (LocalFileStorage behind a Protocol)
│   └── workers/              # scheduled jobs
└── tests/
    ├── unit/                 # state machine, services with fake repositories, validators
    └── integration/          # API + real MySQL (testcontainers, P2)
```

**Dependency rule:** `routes → services → repositories (Protocol) → db`. Services never import SQLAlchemy and never see SQL; they receive repositories through FastAPI's dependency injection (`Depends`). Routes never contain SQL or business rules. This is the "separation of concerns" the marking scheme rewards.

### 3.1 Request flow example — `POST /api/jobs/42/start`
1. `routes/jobs.py::start_job` — FastAPI runs the dependencies first: `get_current_user` (reads and validates the cookie JWT), `require_role(Role.FIELD_STAFF)`, `verify_csrf`. Then it calls `job_service.start(42, user.id)`.
2. `JobService.start` — loads the job, checks the caller is the assignee and is on duty, asks `JobStateMachine.can_transition(ASSIGNED → STARTED)`.
3. Inside one transaction (`async with uow:`): `job_repo.update_status(job, expected_version)` + `history_repo.insert(...)`; commit.
4. Returns a `JobOut` Pydantic model; any domain exception becomes a ProblemDetails response in the registered exception handler.

### 3.2 Data access conventions ("Dapper style" in Python)
```python
# repositories/sql_jobs.py
from sqlalchemy import text

GET_MINE = text("""
    SELECT j.id, j.title, j.status, j.window_start, j.window_end, j.priority, j.version,
           s.name AS site_name, s.address, s.latitude, s.longitude
    FROM jobs j JOIN sites s ON s.id = j.site_id
    WHERE j.assigned_to = :user_id AND j.job_date = :job_date
    ORDER BY j.window_start, FIELD(j.priority,'Urgent','High','Normal','Low')
""")

class SqlJobRepository:
    def __init__(self, conn: AsyncConnection): self.conn = conn
    async def list_for_staff(self, user_id: int, day: date) -> list[JobRow]:
        rows = await self.conn.execute(GET_MINE, {"user_id": user_id, "job_date": day})
        return [JobRow.model_validate(r._mapping) for r in rows]
```
- One repository per aggregate; SQL as module-level `text()` constants (or `.sql` files for long queries).
- **Always bound parameters (`:name`)** — never f-strings or `%` formatting in SQL (SQL injection). Ruff rule `S608` flags it.
- Rows are mapped to Pydantic models with `model_validate(row._mapping)`.
- Repository interfaces are `typing.Protocol` classes in `repositories/base.py`; unit tests pass fake in-memory implementations.
- **Forbidden:** `sqlalchemy.orm`, declarative models, `Session.query`. A CI step fails the build if `sqlalchemy.orm` is imported.
- **"SQL only in repositories" is enforced by Ruff, not by text search.** Ruff's banned-API rule bans importing `sqlalchemy.text` everywhere except `app/repositories/` and `app/db/`, so a stray query anywhere else fails `ruff check` (locally, in the pre-commit hook and in CI). Matching the *import* instead of the characters `text(` means `response.text()` or `path.read_text()` can never cause a false alarm:

```toml
# backend/pyproject.toml
[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "S", "TID", "ASYNC"]   # S = security rules (bandit)

[tool.ruff.lint.flake8-tidy-imports.banned-api]
"sqlalchemy.text".msg = "Write SQL only in app/repositories/ (see technical-design §3.2)"

[tool.ruff.lint.per-file-ignores]
"app/repositories/**" = ["TID251"]
"app/db/**" = ["TID251"]
"tests/**" = ["S101", "TID251"]          # asserts and SQL fixtures are fine in tests
```

## 4. Frontend structure

```
frontend/src/app/
├── core/          # auth service, error interceptor, role guards, outbox (offline)
├── shared/        # async-state, status-chip, confirm-dialog, form-error mapper, map component
├── features/
│   ├── auth/      # login
│   ├── dashboard/
│   ├── schedule/  # day + week views
│   ├── jobs/      # list, form, detail
│   ├── map/       # live map
│   ├── customers/ # + sites
│   ├── users/
│   └── field/     # my-day, job detail, report, pending uploads (mobile-first)
└── app.routes.ts  # lazy-loaded feature routes, guarded by role
```

- **Auth:** no token in the frontend. `provideHttpClient(withXsrfConfiguration({ cookieName: 'XSRF-TOKEN', headerName: 'X-XSRF-TOKEN' }))` adds the CSRF header; `AuthService` calls `GET /api/auth/me` on startup (APP_INITIALIZER) to know the user and role.
- **HTTP interceptors:** `ErrorInterceptor` turns 401 into "session expired → login" and passes ProblemDetails to the caller.
- **Dev server:** `proxy.conf.json` proxies `/api` to the API so the browser sees one origin (cookies + CSRF work the same as in Docker).
- **Role landing:** Admin/Planner → `/dashboard`; FieldStaff → `/field/today`.
- **State:** Angular signals + services; no NgRx (not needed for this size).
- **Server errors on forms:** `applyServerErrors(form, problem)` sets `form.get(field).setErrors({ server: msg })`.
- **Visual rules:** [ui-design-system.md](ui-design-system.md) and the mockups canvas.

## 5. Database

- Migrations: `backend/migrations/versions/NNNN_description.py`. Each migration's `upgrade()` runs **raw SQL** (`op.execute("""CREATE TABLE …""")`), not autogenerate — we have no ORM models, and the schema is ours to write. The API container runs `alembic upgrade head` before starting Uvicorn. **Never edit a merged migration — add a new one.**
- Seed (`0002_seed_data`, `0003_seed_customers_sites_jobs`): 1 admin, 2 planners, 4 field staff, 5 customers, 10 sites in Lahore, and ~30 jobs across this week with every status represented today.
- Indexes: `jobs(job_date, assigned_to)`, `jobs(status, job_date)`, `location_pings(user_id, recorded_at)`, `job_status_history(job_id)`, `job_status_history(new_status, changed_at)` (the dashboard; migration `0006`).
- All times `DATETIME` in UTC; dates of jobs are local business dates (`DATE`).
- Pictures: [entity relationship diagram](diagrams/erd.png) (tables, columns, keys, indexes as built) and [job state diagram](diagrams/job-state.png) (allowed status changes, who, extra checks).

## 6. Security

Full reasoning in [ADR-0003](adr/0003-jwt-authentication.md). Owner: M1.

### 6.1 Authentication flow
```
Login form ──POST /api/auth/login {email,password}──► API
   API: rate limit → find user → BCrypt verify → is_active?
   ◄── 200 { user, expiresAt }
       Set-Cookie: ff_access=<JWT>; HttpOnly; Secure; SameSite=Strict; Path=/api; Max-Age=28800
       Set-Cookie: XSRF-TOKEN=<antiforgery>; Secure; SameSite=Strict; Path=/   (readable by JS)

Every later request:
   browser sends ff_access cookie automatically
   Angular adds header X-XSRF-TOKEN on POST/PUT/PATCH/DELETE
   API (FastAPI dependencies, in order):
        get_current_user: read JWT from cookie (or Bearer header) → PyJWT decode with issuer/audience/
                          lifetime/algorithm checks → load user (is_active, role, token_version)
                          → reject if inactive or tv mismatch
        verify_csrf:      for cookie-authenticated POST/PUT/PATCH/DELETE, header must match cookie
        require_role(...) → ownership check in the service
```

### 6.2 Controls

| Concern | Implementation |
|---|---|
| Token theft by XSS | Token only in `HttpOnly` cookie — never in JS, `localStorage` or response body |
| CSRF | `SameSite=Strict` + double-submit token: the API sets a random, HMAC-signed `XSRF-TOKEN` cookie; Angular copies it into `X-XSRF-TOKEN`; the `verify_csrf` dependency checks header == cookie and the signature (`hmac.compare_digest`). Bearer-header requests (Swagger/tests) are exempt |
| Token contents | Claims: `sub`, `tv` (token_version), `jti`, `iat`, `exp`, `iss`, `aud`. No name, email or role: those are read from the database on every request |
| Signing | HS256; key from `JWT_SECRET` (≥ 32 bytes). **API refuses to start** if missing, short, or the placeholder (validated by pydantic-settings) |
| Validation | `jwt.decode(token, key, algorithms=["HS256"], audience=…, issuer=…, leeway=60, options={"require": ["exp", "iat", "sub", "tv"]})` — passing `algorithms` explicitly blocks `alg: none` and algorithm-switching attacks |
| Revocation | `users.token_version` checked every request; bumped on logout, password reset, role change, deactivation |
| Role changes | Role read from the DB on each request, not trusted from the token |
| Passwords | `bcrypt` (cost 12); min 8 chars; never logged or returned |
| Brute force | slowapi limit `5/minute` per IP on `/auth/login` and `/users/{id}/reset-password`; generic `401 INVALID_CREDENTIALS` |
| Authorization | Every router is created with `dependencies=[Depends(get_current_user)]`; routes add `Depends(require_role(...))`; field endpoints check `job.assigned_to == user.id` in the service. A unit test walks `app.routes` and fails if any non-public route lacks auth |
| Uploads | Size checked while streaming (5 MB), content verified with Pillow (`Image.open().verify()`, JPEG/PNG only), random UUID file names, served by `GET /api/files/{id}` with auth + ownership check (works in `<img>` because of the cookie) |
| Headers (nginx) | `Content-Security-Policy` (below), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` (OpenStreetMap blocks tile requests that carry no Referer), `Strict-Transport-Security` on HTTPS |
| Logs | Request logging middleware never logs `Authorization` or `Cookie` headers or request bodies of `/auth/*` |
| Secrets | Only in `.env` (git-ignored); GitHub secret scanning + push protection on |
| Frontend | No `innerHTML` with user data, no `bypassSecurityTrust*`; relative `/api` URLs only (required for Angular's XSRF header) |

### 6.3 Content-Security-Policy (nginx)
```
default-src 'self';
script-src 'self';
style-src 'self' 'unsafe-inline';          # Angular Material inline styles
img-src 'self' data: blob: https://*.tile.openstreetmap.org;
connect-src 'self';
font-src 'self' data:;
object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```
FastAPI's Swagger UI loads its JS/CSS from a CDN and uses inline script, so the `/swagger` location gets its own relaxed CSP (or serve the Swagger assets locally — see FastAPI docs "self-hosting JavaScript and CSS for docs").

### 6.4 Implementation rules (the bugs that usually slip in)

These are where a correct design still gets a security bug in code. Reviewers check each one; the security tests in [security-test-plan.md](security-test-plan.md) prove them.

| # | Rule | Bug it prevents |
|---|---|---|
| 1 | If an `Authorization: Bearer` header is present, authenticate **only** with it and skip CSRF; otherwise use **only** the cookie and **require** CSRF on POST/PUT/PATCH/DELETE. Never mix the two | CSRF bypass by sending a junk Bearer header next to the cookie |
| 2 | `verify_csrf` is a router-level dependency on every authenticated router, **including `/auth/logout`** | Forced logout, a missed route left unprotected |
| 3 | GET endpoints never change data | CSRF through a link or `<img>` (SameSite does not cover every case) |
| 4 | Compare tokens with `hmac.compare_digest`, never `==` | Timing attacks on the CSRF token |
| 5 | Login for an unknown email still runs a bcrypt check against a dummy hash | Finding valid emails by response time |
| 6 | Input models never contain `role`, `is_active`, `assigned_to` or `version` unless the endpoint is meant to change them (separate `UserUpdateByAdmin` model) | Mass assignment: a field worker making themselves Admin |
| 7 | Every `/{id}` lookup for FieldStaff checks ownership in the service (jobs, reports, files, sites) | IDOR: reading another worker's job or photo by changing the number in the URL |
| 8 | Uploaded files are saved under a server-generated UUID name; the client's filename is never used in a path | Path traversal (`../../app/main.py`) |
| 9 | Start Uvicorn without `--reload` in Docker; FastAPI `debug=False`; the catch-all handler returns no traceback | Leaking code and settings in error pages |
| 10 | `/auth/token` (Bearer for Swagger) is not registered at all when `APP_ENV=production` | A second login path without rate limiting or cookies in production |
| 11 | No CORS middleware is added | Other sites reading API responses with the user's cookie |
| 12 | Every SQL value is a bound parameter; Ruff rule `S608` flags string-built SQL | SQL injection |
| 13 | `/auth/login` and every cookie-authenticated change request refuse an `Origin` header that names another site (`verify_origin`); nginx passes the browser's `Host` (with its port) through with `$http_host` | Login CSRF: a hidden form on another site logging a victim into the attacker's account |

### 6.5 Known limits (stated honestly)
- No refresh tokens: a session lasts 8 h (one field shift). Next month: short access token + rotating refresh token.
- Logout signs the user out on all devices (single `token_version` per user).
- One extra primary-key query per request for revocation; fine at our scale.
- Swagger: FastAPI's "Authorize" button uses `POST /api/auth/token` (dev only) to get a Bearer token.
- The login and password-reset rate limits count in the API process's memory (slowapi's default storage), and the scheduler runs inside the same process (§10). Run the API as **one process**, as Compose does. With several, each would count on its own, so the limit gets looser by the number of processes, and each would start its own scheduler.
- Duty ends 12 h after it started or at the next Asia/Karachi midnight, whichever is first (§10), so a night shift ends at midnight. The worker goes on duty again; the app then shows "Your duty has ended" when a job start is refused.

## 7. Error handling

All errors use RFC 7807 **ProblemDetails** (`application/problem+json`), produced by exception handlers registered in `core/errors.py`:

```json
{
  "type": "https://fieldforce/errors/invalid-transition",
  "title": "Invalid status transition",
  "status": 409,
  "code": "INVALID_TRANSITION",
  "detail": "A Completed job cannot be started.",
  "correlationId": "c1a5…"
}
```

| Situation | Status | `code` | Raised by |
|---|---|---|---|
| Validation failed | 400 | `VALIDATION_FAILED` (+ `errors: { field: [msg] }`) | Pydantic `RequestValidationError` — handler converts FastAPI's default 422 into our 400 shape; services raise `ValidationFailedError` for rules Pydantic cannot see (e.g. complete without a report) |
| Not logged in / bad token | 401 | `UNAUTHORIZED` / `INVALID_CREDENTIALS` | `get_current_user`, login |
| CSRF header missing/wrong | 400 | `CSRF_FAILED` | `verify_csrf` |
| Wrong role / not your job | 403 | `FORBIDDEN`, `NOT_ON_DUTY` | `require_role`, services |
| Not found | 404 | `NOT_FOUND` | `NotFoundError` |
| Bad state transition | 409 | `INVALID_TRANSITION` | `InvalidTransitionError` |
| Job is not scheduled for today (start) | 409 | `JOB_NOT_TODAY` | `JobNotTodayError` |
| Someone else changed it | 409 | `CONCURRENT_MODIFICATION` | `ConcurrencyError` |
| Delete blocked by data | 409 | `IN_USE` | `InUseError` |
| Too many requests | 429 | `RATE_LIMITED` | slowapi |
| Unexpected | 500 | `INTERNAL_ERROR` (no traceback; logged with correlation id) | catch-all `Exception` handler |

## 8. Logging and observability

- `CorrelationIdMiddleware` (`core/logging.py`, pure ASGI) reads `X-Correlation-Id` when it is 8–64 characters of `A-Z a-z 0-9 _ -`, otherwise creates a UUID4. It adds the id to the response header, to every log line (structlog and standard-library, so uvicorn and libraries too) as `correlationId`, and to every ProblemDetails body.
- Request log line per request: method, path (no query string), status, `durationMs`, `userId` when signed in (never headers, cookies, or bodies).
- `/api/health` (liveness) and `/api/health/ready` (runs `SELECT 1` on MySQL) — used by the Docker Compose `healthcheck`.

## 9. Offline design (field app)

```
 action ──► HTTP call ──ok──► done
               │
           network error
               ▼
     IndexedDB outbox {id, clientRequestId, method, url, body, files, attempts}
               │  on 'online' event / every 30 s (back-off)
               ▼
           replay ──ok──► remove
               │
           4xx (e.g. 409) ──► "needs attention" list with server message
```

Server side: `client_request_id` unique index on `job_reports`; start/complete/fail accept an optional `clientRequestId`, stored in `job_action_requests` in the same transaction as the status change, and return the original result for a repeat (the same id on a different request is `422 IDEMPOTENCY_KEY_REUSED`).

## 10. Location tracking

- Field app: `navigator.geolocation.watchPosition` only while on duty; throttled to one ping per 30 s.
- `POST /api/locations` — rejected with 403 `NOT_ON_DUTY` if no open duty session.
- `GET /api/locations/current` — latest ping per on-duty user (within last 10 min) joined with their current Started/next Assigned job.
- Live map polls every **15 s** (see ADR-0005).
- `close_stale_duty_sessions` (APScheduler job, every `DUTY_AUTOCLOSE_INTERVAL_MINUTES`, default 5) closes a session `DUTY_AUTOCLOSE_HOURS` after it started, or at the first midnight (Asia/Karachi) after it started if that comes sooner. It sets `ended_at` to that moment and never deletes the session.
- `delete_old_pings` (APScheduler job, every `PING_RETENTION_INTERVAL_HOURS`, default 24) deletes pings older than `PING_RETENTION_DAYS`, `PING_RETENTION_BATCH_SIZE` rows per `DELETE … LIMIT`, until none are left.
- Both jobs also run once when the API starts. A failed run is logged and the next one still happens. The jobs live in `app/workers/` and are started and stopped by the FastAPI lifespan, so run the API as one process (one scheduler).

## 11. File storage

`FileStorage` Protocol with a `LocalFileStorage` implementation writing to `/data/uploads/{yyyy}/{MM}/{guid}.jpg`. The DB stores the relative path. Files are served by `GET /api/files/{id}` (authorized). Swapping to S3 later = new implementation, no other change.

## 12. Testing strategy

| Level | What | Tool | Minimum |
|---|---|---|---|
| Unit | `JobStateMachine` (every allowed and forbidden transition), services with fake repositories, Pydantic validators, JWT/CSRF helpers | pytest | State machine 100 % of transitions |
| API | Routes through `httpx.AsyncClient` with dependency overrides (auth, roles, CSRF, error shapes) | pytest + httpx | Auth + jobs routes |
| Integration (P2) | Repositories against real MySQL | testcontainers-python | Job repo + concurrency |
| Frontend unit | Guards, form-error mapper, outbox | Angular test runner | Key services |
| E2E (P2) | Login → assign → field complete | Playwright | One happy path |
| Manual | Demo script on a real phone | — | Before every milestone |

## 13. Configuration

All config through environment variables, loaded and validated by `core/config.py` (pydantic-settings). The API refuses to start if a required value is missing or invalid.

| Variable | Example | Used by |
|---|---|---|
| `MYSQL_ROOT_PASSWORD` | `change-me` | db |
| `MYSQL_DATABASE` | `fieldforce` | db |
| `DATABASE_URL` | `mysql+asyncmy://root:…@db:3306/fieldforce` | api |
| `JWT_SECRET` | 32+ random chars (`openssl rand -base64 48`) — API won't start otherwise | api |
| `JWT_ISSUER` / `JWT_AUDIENCE` | `fieldforce` | api |
| `JWT_EXPIRY_HOURS` | `8` | api |
| `COOKIE_SECURE` | `true` (keep true; localhost counts as secure) | api |
| `UPLOADS_PATH` | `/data/uploads` | api |
| `PING_RETENTION_DAYS` | `30` | api |
| `DUTY_AUTOCLOSE_HOURS` | `12` | api |
| `DUTY_AUTOCLOSE_INTERVAL_MINUTES` | `5` | api |
| `PING_RETENTION_INTERVAL_HOURS` | `24` | api |
| `PING_RETENTION_BATCH_SIZE` | `1000` | api |
| `APP_ENV` | `development` / `production`; unset means `production` (production disables `/auth/token`) | api |

## 14. Deployment

- **Submission / grading:** `docker compose up --build` on any machine with Docker.
- **Always-on public link (for the teacher):** an always-on EC2 instance runs the same Compose stack as its own project (`-p fieldforce`). A Tailscale sidecar container named `fieldforce` publishes it with Funnel → `https://fieldforce.<tailnet>.ts.net`. See ADR-0007. Deployed from GitHub by the `deploy` workflow (SSH → `git pull && docker compose up -d --build`). See ADR-0007.
- **Live demo backup:** the lead's laptop with the same Compose + Funnel setup.
- **Addresses:** cookies are per address and phones need HTTPS. Development uses `localhost`; phones and the demo use the Tailscale HTTPS link only; LAN IPs over HTTP are not supported (Secure cookie, GPS and camera are blocked). Full rules: CONTRIBUTING §7.
- **CI artefacts (P2):** images pushed to GHCR on tags `v*`.

## 15. Ownership map

| Area | Owner | Sections |
|---|---|---|
| Repo, CI, Docker, schema, error handling, state machine, concurrency, auth & security, README, deployment and shared-host isolation | M1 — Maaz Hameed | §1, §2, §5, §6, §7, §13, §14, ADR-0003, ADR-0004, ADR-0007 |
| Seed data, Swagger, users/customers/sites/jobs API, status history | M2 — Amos Shahzad | §3, ADR-0001, ADR-0002 |
| Angular app, shared UI kit, planner screens, nginx headers | M3 — Shehzad Shafique | §4, §6.3, ui-design-system.md |
| Field app, reports & file storage, offline outbox | M4 — Hussain Raza | §9, §11, ADR-0006 |
| Duty, location, live map, dashboard, privacy, logging, rate limiting | M5 — Moeed Zahid | §8, §10, ADR-0005 |
