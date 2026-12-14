# Backlog — FieldForce

> Generated from `scripts/github/backlog.json` (the single source). Edit the JSON, not this file; GitHub Issues are created from the same data by `scripts/github/bootstrap.py`.

Owners: M1 Maaz · M2 Amos · M3 Shehzad · M4 Hussain · M5 Moeed (see `scripts/github/team.json`).
**7 epics · 25 features · 74 tasks**


## E1 — Foundations & DevOps  ·  epic owner M1  ·  M0 Foundations
Repo, CI, Docker Compose, walking skeleton, quality gates. Everything the rest of the team builds on.

### Feature: Repository & workflow setup
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Create GitHub org, repo, Project board, invite members | M1 | area:devops, priority:high | M0 Foundations | ☐ All 5 members have write access<br>☐ Board has columns Todo / In progress / In review / Done<br>☐ Bootstrap script run: labels, milestones, issues exist |
| Enable branch protection on main | M1 | area:devops, priority:high | M0 Foundations | ☐ No direct pushes<br>☐ Pull request required, no approval needed<br>☐ CI status checks required<br>☐ Squash merge only |
| Add .editorconfig, .gitignore, .env.example, commitlint + pre-commit hooks (Husky for frontend, pre-commit/ruff for backend) | M1 | area:devops | M0 Foundations | ☐ Bad commit message is rejected locally<br>☐ ruff (backend) and Prettier (frontend) run on staged files |

### Feature: Walking skeleton (end to end)
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Scaffold FastAPI backend (uv, pyproject, app/ layers, tests/, ruff, pytest) | M1 | area:backend, priority:high | M0 Foundations | ☐ uv run pytest and uv run ruff check pass<br>☐ Folders follow technical-design §3: api/routes, services, repositories, domain, core, db<br>☐ create_app() factory with /api/health<br>☐ pyproject.toml has the Ruff config from technical-design §3.2 (S rules, banned sqlalchemy.text outside repositories/db) |
| Unblock the team: stub get_current_user + DEV_FAKE_ROLE (dev only) | M1 | area:backend, priority:high | M0 Foundations | ☐ Same function signature as the real dependency, so routes never change<br>☐ Only active when APP_ENV=development; API refuses to start with DEV_FAKE_ROLE set in production<br>☐ Pushed to main by midday 14 Dec |
| Scaffold Angular app with Material, routing, PWA, ESLint, Prettier | M1 | area:frontend, priority:high | M0 Foundations | ☐ npm run build and lint pass<br>☐ App shell with toolbar and empty routes<br>☐ proxy.conf.json proxies /api so dev uses one origin (cookie auth)<br>☐ environment apiBaseUrl is exactly '/api' (no host); ESLint no-restricted-syntax rule fails on string literals starting with 'http://localhost' or 'http://127.0.0.1'<br>☐ ng serve binds to localhost only (default) so the dev server cannot be opened from a Wi-Fi IP |
| Docker Compose: db + api + web (nginx proxy /api, /swagger) | M1 | area:devops, priority:high | M0 Foundations | ☐ docker compose up --build works on a clean machine<br>☐ Healthchecks on db and api<br>☐ Uploads stored in a named volume<br>☐ web published as 127.0.0.1:${WEB_PORT}:80 (not reachable from Wi-Fi IPs; Tailscale Funnel still works because it proxies to localhost)<br>☐ api and db have no published ports (only reachable through nginx / the Docker network)<br>☐ API adds no CORS middleware, so any cross-origin call fails immediately in development<br>☐ api image: python:3.12-slim, runs 'alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000' |
| Alembic setup (raw SQL migrations) + 0001 initial schema | M1 | area:db, priority:high | M0 Foundations | ☐ All tables from spec §5 created by alembic upgrade head<br>☐ API container runs migrations before Uvicorn starts<br>☐ No autogenerate, no ORM metadata |
| Swagger at /swagger with Authorize button, tags, summaries and examples | M2 | area:backend | M0 Foundations | ☐ /swagger loads through nginx<br>☐ Every route has a summary and response models<br>☐ Error responses (ProblemDetails) documented |
| Angular mock services for every API in the contract (switchable per feature) | M3 | area:frontend, priority:high | M0 Foundations | ☐ One mock per API group returning api-contract.md shapes<br>☐ Each feature switches to the real HttpClient service by changing one provider<br>☐ Each fake is removed when its real API is merged; no screen uses a fake at release |

### Feature: CI & quality gates
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| GitHub Actions CI: build, test, lint for backend and frontend | M1 | area:devops, priority:high | M0 Foundations | ☐ Runs on every PR and push to main<br>☐ Fails the PR on test or lint failure<br>☐ CI step fails if frontend/src contains 'http://localhost' or 'http://127.0.0.1'<br>☐ Backend job fails if sqlalchemy.orm is imported; Ruff blocks SQL outside app/repositories<br>☐ pip-audit and npm audit (high) run on every PR |
| Enable Dependabot and CodeQL | M1 | area:devops | M0 Foundations | ☐ Weekly dependency PRs for pip, npm, actions, docker<br>☐ CodeQL runs for Python and JS/TS |

## E2 — Authentication & User Management  ·  epic owner M1  ·  M1 Core
Login, JWT, roles enforced on the server, role-based landing, admin user management.

### Feature: Login, cookie auth & token security
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| POST /auth/login, /auth/me, /auth/logout with bcrypt and JWT in HttpOnly cookie | M1 | area:backend, priority:high, type:security | M1 Core | ☐ Login sets ff_access cookie: HttpOnly, Secure, SameSite=Strict, Path=/api, 8 h<br>☐ Token never in response body<br>☐ Any failure → 401 INVALID_CREDENTIALS (same message)<br>☐ get_current_user reads token from cookie or Bearer header<br>☐ Logout clears cookies |
| Explicit JWT validation settings + refuse to start with weak or missing key | M1 | area:backend, priority:high, type:security | M1 Core | ☐ jwt.decode with algorithms=['HS256'], audience, issuer, leeway=60, required claims<br>☐ Unit test: token with alg none / wrong key / expired / wrong audience is rejected<br>☐ API fails at startup if JWT_SECRET < 32 bytes or placeholder (pydantic-settings validator) |
| CSRF protection: HMAC-signed double-submit token (verify_csrf dependency) with Angular XSRF support | M1 | area:backend, area:frontend, priority:high, type:security | M1 Core | ☐ XSRF-TOKEN cookie issued on login and /auth/me<br>☐ Cookie-authenticated POST/PUT/PATCH/DELETE without matching X-XSRF-TOKEN → 400 CSRF_FAILED<br>☐ Bearer-header requests exempt<br>☐ Angular sends header automatically (withXsrfConfiguration)<br>☐ Unit tests for valid, missing and tampered tokens |
| Token revocation with users.token_version | M1 | area:backend, area:db, priority:high, type:security | M1 Core | ☐ Migration adds token_version<br>☐ get_current_user rejects inactive users and tv mismatch; role taken from DB<br>☐ Bumped on logout, password reset, role change, deactivation<br>☐ Test: old token fails right after logout |
| Login screen, AuthService (/auth/me on startup), role guards, role landing | M1 | area:frontend, priority:high | M1 Core | ☐ No token stored in JS or localStorage<br>☐ Admin/Planner land on /dashboard, FieldStaff on /field/today<br>☐ 401 anywhere → 'session expired' → login<br>☐ Form validation + server error shown |
| Rate limit login and reset-password (5/min per IP) | M5 | area:backend, type:security | M1 Core | ☐ 6th attempt within a minute → 429 RATE_LIMITED |
| Security headers in nginx: CSP, nosniff, frame DENY, referrer, HSTS | M3 | area:devops, type:security | M1 Core | ☐ CSP as technical-design §6.3; app and map work with it<br>☐ Relaxed CSP only on /swagger<br>☐ No console CSP violations in the main flows |
| Dev-only POST /auth/token for Swagger Authorize; never log Authorization/Cookie headers | M4 | area:backend, type:security | M1 Core | ☐ Endpoint disabled when APP_ENV=production<br>☐ Log output checked: no tokens or cookies |

### Feature: User management
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Users API: list/get/create/update/deactivate/reset password | M2 | area:backend | M1 Core | ☐ Admin only (403 for others)<br>☐ Email unique → 400 on field email<br>☐ Deactivated user's token rejected |
| Users screens: list + form (Admin) | M3 | area:frontend | M1 Core | ☐ Loading/empty/error states<br>☐ Confirm before deactivate<br>☐ Snackbar on save |

### Feature: Cross-cutting backend
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Exception handlers → ProblemDetails with codes (incl. 422 → 400 VALIDATION_FAILED) | M1 | area:backend, priority:high | M1 Core | ☐ No stack trace reaches client<br>☐ Codes as in technical-design §7 |
| structlog request logging + correlation ID + /health endpoints | M5 | area:backend | M1 Core | ☐ Each log line has correlationId<br>☐ /api/health/ready fails when MySQL is down<br>☐ No headers or auth bodies logged |
| Seed data migration (users, customers, sites, jobs this week) | M2 | area:db | M1 Core | ☐ Demo logins listed in README work<br>☐ Jobs in every status exist for today |

### Feature: Security verification
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Security test suite: authentication and CSRF (docs/security-test-plan.md A1–A14, C1–C8) | M1 | area:backend, type:security, type:test, priority:high | M2 Beyond the brief & Polish | ☐ Every test in sections A and C exists in backend/tests/security/ and passes in CI<br>☐ Route-coverage tests C8 and Z1 fail if a new route lacks auth or CSRF |
| Security test suite: authorization, IDOR and input (Z1–Z8, D1–D8) — each owner adds tests for their routes | M4 | area:backend, type:security, type:test, priority:high | M2 Beyond the brief & Polish | ☐ M1: Z5<br>☐ M2: Z4, D1, D6, D7<br>☐ M4: Z4 (reports/files), D2–D5<br>☐ M5: Z7, Z8<br>☐ M1: Z1–Z3, Z6, D8 |
| Pre-demo security check: DevTools checklist + OWASP ZAP baseline scan | M4 | area:devops, type:security | M3 Release | ☐ Checklist in security-test-plan §3 all ticked<br>☐ ZAP baseline report has no High findings; Mediums fixed or written down with a reason |

## E3 — Jobs Domain & API  ·  epic owner M2  ·  M1 Core
Customers, sites, jobs, the status state machine, status history and concurrency.

### Feature: Customers & sites API
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Customers CRUD API (hand-written SQL repository + service + Pydantic models) | M2 | area:backend | M1 Core | ☐ Paged, searchable list<br>☐ Delete in use → 409 IN_USE |
| Sites CRUD API with coordinates | M2 | area:backend | M1 Core | ☐ Lat/lng validated to valid ranges<br>☐ Filter by customerId |

### Feature: Jobs CRUD & queries
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Jobs CRUD API | M2 | area:backend, priority:high | M1 Core | ☐ windowEnd > windowStart validated<br>☐ Edit only while Created/Assigned<br>☐ Delete only while Created |
| Planner queries: GET /jobs filters + GET /jobs/schedule | M2 | area:backend, priority:high | M1 Core | ☐ Filter by date range, status, assignedTo, unassigned<br>☐ Schedule groups jobs by staff with an unassigned list |
| Field query: GET /jobs/mine ordered by window then priority | M2 | area:backend, priority:high | M1 Core | ☐ Returns only the caller's jobs<br>☐ Correct order |

### Feature: Status flow
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| JobStateMachine + unit tests for every transition | M1 | area:backend, priority:high, type:test | M1 Core | ☐ Every allowed and forbidden transition has a pytest case (parametrised)<br>☐ Completed job cannot be started (409 INVALID_TRANSITION) |
| Status endpoints: assign/unassign/start/complete/fail + history writes in one transaction | M1 | area:backend, priority:high | M1 Core | ☐ History row for every change<br>☐ Only assignee can start/complete/fail<br>☐ Complete requires a report<br>☐ Fail requires reason |
| GET /jobs/{id}/history | M2 | area:backend | M1 Core | ☐ Ordered oldest → newest with changedBy name |

### Feature: Concurrency (two planners, one job)
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Optimistic locking with version column → 409 CONCURRENT_MODIFICATION | M1 | area:backend, priority:high | M1 Core | ☐ Stale version update affects 0 rows and returns 409 with current job<br>☐ Integration or unit test proves it |

## E4 — Planner Web App  ·  epic owner M3  ·  M1 Core
Office-side screens: schedule day/week, jobs, customers, sites.

### Feature: Shared UI kit
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Shared components: async-state, status-chip, confirm-dialog, snackbar service, server-error form mapper | M3 | area:frontend, priority:high | M1 Core | ☐ Used by every feature<br>☐ Status colours as in spec §7.3 |
| App layout: role-aware navigation, responsive shell, theme | M3 | area:frontend | M1 Core | ☐ Nav shows only allowed items per role<br>☐ One colour palette |

### Feature: Customers & sites screens
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Customers list + form | M3 | area:frontend | M1 Core | ☐ Loading/empty/error<br>☐ Confirm delete; 409 IN_USE message shown |
| Sites list + form with Leaflet pin picker | M3 | area:frontend | M1 Core | ☐ Click map to set coordinates<br>☐ Validation errors against fields |

### Feature: Jobs screens
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Job list with filters (date range, status, staff) | M3 | area:frontend | M1 Core | ☐ Filters reflected in URL<br>☐ Paging |
| Job form: create/edit/assign with conflict handling | M3 | area:frontend, priority:high | M1 Core | ☐ 409 CONCURRENT_MODIFICATION shows message + Reload<br>☐ Server field errors mapped |
| Job detail: info, status history timeline, report photos + signature | M3 | area:frontend | M1 Core | ☐ Photos open full size<br>☐ History timeline readable |

### Feature: Schedule views
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Day view: staff × hours grid with unassigned lane | M3 | area:frontend, priority:high | M1 Core | ☐ Unassigned jobs clearly visible on top<br>☐ Click job → detail; assign from the view |
| Week view: staff × days grid | M3 | area:frontend, priority:high | M1 Core | ☐ Switch Day/Week keeps the date<br>☐ Status chips coloured |

## E5 — Field Mobile App & Reports  ·  epic owner M4  ·  M1 Core
Phone-first screens for field staff, job reports with photos and signature, offline outbox.

### Feature: Field job flow
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| My day screen: ordered jobs, duty banner, big thumb-zone actions | M4 | area:mobile, priority:high | M1 Core | ☐ Usable one-handed at 360 px<br>☐ Loading/empty/error states<br>☐ If window.isSecureContext is false, show a full-width warning: 'Open this app from the HTTPS link — location, camera and login need it' and disable the duty toggle |
| Field job detail: site, contact (tap to call), directions link, actions | M4 | area:mobile, priority:high | M1 Core | ☐ Start/Fail buttons follow the state machine<br>☐ Confirm before fail |
| Fail job screen with reason | M4 | area:mobile | M1 Core | ☐ Reason required<br>☐ Success feedback |

### Feature: Job report
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Report API: multipart upload, photo validation, signature, file storage | M4 | area:backend, priority:high | M1 Core | ☐ 1–5 photos, ≤5 MB, jpeg/png sniffed<br>☐ clientRequestId makes it idempotent<br>☐ Files served via GET /api/files/{id} with auth + ownership check; loads directly in <img> via the cookie |
| Report screen: notes, camera/photo picker with compression, signature pad | M4 | area:mobile, priority:high | M1 Core | ☐ Photos compressed to ≤1600 px<br>☐ Signature clear/redo<br>☐ Submit completes the job |

### Feature: Offline
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| PWA app shell caching (service worker) | M4 | area:mobile, type:beyond-brief | M1 Core | ☐ App opens with network off after first visit |
| IndexedDB outbox with retry, pending screen and banner | M4 | area:mobile, type:beyond-brief, priority:high | M1 Core | ☐ Report submitted offline is sent automatically when back online<br>☐ No duplicate report on retry<br>☐ Rejected items shown as needs attention |

## E6 — Location, Live Map, Dashboard & Privacy  ·  epic owner M5  ·  M1 Core
Duty sessions, location pings, live map, server-computed dashboard, privacy controls.

### Feature: Duty & location
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Duty API: start/end/me with duty_sessions | M5 | area:backend, priority:high | M1 Core | ☐ Start is idempotent<br>☐ Only one open session per user |
| Location API: POST /locations (on duty only) + GET /locations/current | M5 | area:backend, priority:high | M1 Core | ☐ 403 NOT_ON_DUTY without open session<br>☐ Current = latest ping per on-duty user with current job |
| Field duty toggle + geolocation watch, throttled to 30 s | M5 | area:mobile, priority:high | M1 Core | ☐ Stops watching when off duty<br>☐ Clear ON DUTY banner<br>☐ Permission denied handled |

### Feature: Live map
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Live map screen: Leaflet markers, current job popup, 15 s polling | M5 | area:frontend, priority:high | M1 Core | ☐ Polling pauses when tab hidden<br>☐ Last-seen time shown<br>☐ Empty state when nobody on duty |

### Feature: Dashboard
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Dashboard API: summary + attention list (SQL aggregates) | M5 | area:backend, priority:high | M1 Core | ☐ Counts computed in SQL, definitions as spec §8<br>☐ Unit/integration test for overdue |
| Dashboard screen: four counters + attention list | M5 | area:frontend, priority:high | M1 Core | ☐ Counter click → filtered job list<br>☐ Loading/empty/error states |

### Feature: Privacy
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| DutyAutoCloseService (12 h) and PingRetentionService (30 days) | M5 | area:backend, type:beyond-brief | M1 Core | ☐ Configurable via env<br>☐ Logged when they run |
| Privacy section in spec + admin-only ping history | M5 | area:docs, type:beyond-brief | M1 Core | ☐ Spec §9.1 matches the implementation |

## E7 — Quality, Documentation & Release  ·  epic owner M1  ·  M3 Release
Tests, diagrams, README, contribution statement, demo, release. Each member owns the docs for their area.

### Feature: Testing
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Service unit tests for each area (owners: M2–M5 for their services) | M2 | type:test | M2 Beyond the brief & Polish | ☐ CI green<br>☐ State machine, concurrency, duty rules covered |
| testcontainers-python integration tests for job repository (P2) | M2 | type:test, priority:low | M2 Beyond the brief & Polish | ☐ Runs in CI with Docker |
| Playwright E2E: login → assign → field complete (P2) | M3 | type:test, priority:low | M2 Beyond the brief & Polish | ☐ Runs locally against docker compose |

### Feature: Diagrams & docs
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Architecture diagram: review and update to match the final build | M1 | area:docs, priority:high | M3 Release | ☐ docs/diagrams/architecture.png matches the implemented system<br>☐ Exported again from architecture.drawio after any change |
| ERD, state diagram and wireframe images in docs/diagrams | M5 | area:docs | M3 Release | ☐ Match the implemented schema |
| Finalise specification (sync with implementation) | M4 | area:docs, priority:high | M3 Release | ☐ Any divergence from design written down with reason |
| README verified on a clean machine | M5 | area:docs, priority:high | M3 Release | ☐ A member who did not write it runs it from scratch |
| Contribution statement with PR links per member | M1 | area:docs, priority:high | M3 Release | ☐ One page, every member signs off |

### Feature: Demo & release
| Task | Owner | Labels | Milestone | Acceptance criteria |
|---|---|---|---|---|
| Always-on deployment: EC2 + own Tailscale sidecar (https://fieldforce.<tailnet>.ts.net) | M1 | area:devops, priority:high | M2 Beyond the brief & Polish | ☐ Follow docs/deployment-runbook.md §2–§3 exactly<br>☐ Runs as its own Compose project (-p fieldforce); nothing else on the host is touched<br>☐ Tailscale sidecar with hostname fieldforce, tag:fieldforce auth key in the server .env, funnel allowed in the tailnet policy<br>☐ docker-compose.prod.yml sets mem_limit, cpus 1.0, restart: unless-stopped and log rotation<br>☐ Production .env on the server only (APP_ENV=production, new secrets)<br>☐ https://fieldforce.<tailnet>.ts.net works on a phone on mobile data and after a reboot<br>☐ Link added to README; other services on the host still healthy after deploy<br>☐ Server managed only through deploy/ff.sh; deploy/shell-guards.sh sourced in ~/.bashrc and tested (prune and funnel reset ask for confirmation)<br>☐ Other monitoring stacks on the host filter to their own compose project; FieldForce containers absent from them |
| Deploy workflow: GitHub Actions over Tailscale (tag:ci) → ff up, on tag v* and manual run | M1 | area:devops | M2 Beyond the brief & Polish | ☐ Secrets set: EC2_TAILSCALE_HOST, EC2_USER, EC2_SSH_KEY (dedicated deploy key), TS_OAUTH_CLIENT_ID, TS_OAUTH_SECRET<br>☐ Tailnet policy grants tag:ci → host tcp:22 only; security group unchanged<br>☐ Workflow runs git pull && ./deploy/ff.sh up, then ff health<br>☐ No secrets printed in logs |
| Live demo backup: lead laptop with Compose + Funnel, tested on a phone on mobile data | M5 | area:devops, priority:high | M2 Beyond the brief & Polish | ☐ GPS, camera, signature work on a real phone over HTTPS |
| Demo script rehearsal (5–10 min) + viva prep per member | M1 | area:docs | M3 Release | ☐ Timed run under 10 min<br>☐ Each member answers 3 mock questions on their area |
| Tag v1.0.0, generate CHANGELOG, push images to GHCR (P2) | M1 | area:devops | M3 Release | ☐ Release page exists with notes |
