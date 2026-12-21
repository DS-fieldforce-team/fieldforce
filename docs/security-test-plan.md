# Security Test Plan — FieldForce

> The design (ADR-0003, technical-design §6) is sound on paper, but security bugs come from the code, so we **prove** each protection with an automated test. Every test below lives in `backend/tests/security/` and runs in CI on every PR. A failing security test blocks the merge.
> Owner: M1 (Maaz). Each area owner adds the tests for their own endpoints (rows marked with an owner).

## 1. Automated tests (pytest + httpx, against the real app with a test database)

A test called `test_<id>_...` covers that row (for example `test_c4_...` covers C4). `test_plan_matches_tests.py` fails if a row in A or C has no such test. C9 is a code-review row. The route-coverage tests (C8, Z1) fail if a new route is added without CSRF or without a signed-in user.

### Authentication (M1)
| # | Test | Expected |
|---|---|---|
| A1 | Login with the right password | 200; `ff_access` cookie has `HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/api`; **no token in the JSON body** |
| A2 | Login with a wrong password, and with an unknown email | Both 401 `INVALID_CREDENTIALS`, identical body |
| A3 | Login as a deactivated user | 401 `INVALID_CREDENTIALS` |
| A4 | 6 logins in one minute from the same IP | 6th → 429 `RATE_LIMITED` (`application/problem+json`, with `Retry-After`). Counted per real client address: a different address is not affected, and a forged `X-Forwarded-For` from a direct client is ignored (`test_rate_limit.py`) |
| A5 | Call `/api/auth/me` with no cookie | 401 |
| A6 | Token signed with a different secret | 401 |
| A7 | Token with header `alg: none` and no signature | 401 |
| A8 | Expired token (`exp` 2 minutes ago) | 401 |
| A9 | Token with wrong `aud` or `iss` | 401 |
| A10 | Token missing the `tv` claim | 401 |
| A11 | Log out, then reuse the old cookie | 401 |
| A12 | Admin changes a user's role / deactivates them / resets their password → that user's old token | 401 on the next request |
| A13 | App starts with `JWT_SECRET` shorter than 32 bytes or equal to the placeholder | Startup fails with a clear message |
| A14 | `/api/auth/token` with `APP_ENV=production` | 404 (route not registered) |
| A15 | A request with no cookie and no Authorization header | 401 on every protected route; nobody is ever signed in by default |
| A16 | `POST /api/auth/token` in development: right password, wrong password, unknown email, deactivated user, 5000-character password | 200 with a Bearer token and no cookie; 401 (same body) for the failures; 400 for the long password |
| A17 | Log in, call `/auth/me` with a cookie and with a Bearer header (good and junk), log out, log in with a wrong password | No log line contains a token, a cookie value, the XSRF token or a password |

### CSRF (M1)
| # | Test | Expected |
|---|---|---|
| C1 | Cookie-authenticated POST **without** `X-XSRF-TOKEN` | 400 `CSRF_FAILED` |
| C2 | Header present but different from the cookie | 400 `CSRF_FAILED` |
| C3 | Header equals cookie, but the token was forged (bad HMAC signature) | 400 `CSRF_FAILED` |
| C4 | Correct cookie + matching header | 2xx |
| C5 | Cookie **plus** a junk `Authorization: Bearer x` header, no CSRF header | 401 (Bearer is used and is invalid) — **never** 2xx |
| C6 | Valid Bearer token, no cookie, no CSRF header | 2xx (Bearer requests are exempt) |
| C7 | `POST /api/auth/logout` without CSRF header | 400 |
| C8 | Route coverage: walk `app.routes`; every POST/PUT/PATCH/DELETE except `/auth/login` has `verify_csrf` in its dependencies | Test fails if any route is missing it |
| C9 | Route coverage: every GET route changes nothing (code review + no repository write calls in GET handlers) | — |
| C10 | `POST /api/auth/login` with `Origin` of another site (also `null`, another port) | 400 `CSRF_FAILED`, no cookie set |
| C11 | Cookie-authenticated change request with a valid CSRF pair but `Origin` of another site | 400 `CSRF_FAILED`, nothing changed |

### Authorization (each owner for their routes)
| # | Test | Owner | Expected |
|---|---|---|---|
| Z1 | Route coverage: every route except login and health requires `get_current_user` | M1 | Test fails if any route is public by mistake |
| Z2 | FieldStaff calls each planner/admin endpoint (users, customers, sites write, jobs list, assign, map, dashboard) | M1 | 403 for every one (parametrised test) |
| Z3 | Planner calls user-management endpoints | M1 | 403 |
| Z4 | FieldStaff A opens FieldStaff B's job, history, report and photo by id | M2, M4 | 403 for job and history (API contract), 404 for reports and files to keep their existence private |
| Z5 | FieldStaff A starts / completes / fails B's job | M1 | 403 |
| Z6 | FieldStaff sends `role: "Admin"` or `is_active` in any body they can post | M1 | Field ignored or 400; role unchanged in DB |
| Z7 | FieldStaff posts a location while off duty | M5 | 403 `NOT_ON_DUTY`, nothing stored |
| Z8 | FieldStaff reads `/api/locations/current` | M5 | 403 |
| Z9 | Planner and FieldStaff read `/api/locations/history` | M5 | 403, no coordinates in the body, nothing logged |
| Z10 | Anonymous reads `/api/locations/history` | M5 | 401 |

### Input and data (M2, M4)
| # | Test | Expected |
|---|---|---|
| D1 | SQL injection strings in search and filter params (`' OR 1=1 --`, `"; DROP TABLE jobs; --`) | Treated as plain text; no error, no extra rows |
| D2 | Upload a `.php`/`.html` file renamed to `.jpg` | 400 (Pillow verification fails) |
| D3 | Upload 6 MB image | 413 / 400 before the whole file is stored |
| D4 | Upload with filename `../../app/main.py` | Saved under a UUID name inside the uploads folder only |
| D5 | Report text containing `<script>alert(1)</script>` | Stored as text; shown escaped in Angular (no alert) |
| D6 | Invalid state transitions (Completed → Started, etc.) | 409 `INVALID_TRANSITION` (parametrised over all pairs) |
| D7 | Stale `version` on job update/assign | 409 `CONCURRENT_MODIFICATION`; DB unchanged |
| D8 | Unexpected exception inside a route | 500 `INTERNAL_ERROR` with correlation id; **no traceback** in the body |

## 2. Automated tools in CI

| Tool | What it finds | Where |
|---|---|---|
| Ruff `S` rules (bandit) | Hard-coded secrets, string-built SQL, unsafe calls | `ruff check` in CI and pre-commit |
| Ruff banned-API rule | SQL written outside `app/repositories/` | `ruff check` |
| pip-audit | Python packages with known vulnerabilities | CI backend job |
| npm audit (high+) | npm packages with known vulnerabilities | CI frontend job |
| CodeQL | Injection, XSS and other code-level issues (Python + TypeScript) | CodeQL workflow |
| GitHub secret scanning + push protection | Committed passwords or keys | Repo settings |
| Dependabot | Outdated vulnerable dependencies | Weekly PRs |
| OWASP ZAP baseline scan (P2) | Missing security headers, cookie flags, info leaks on the running app | Manual run before release: `docker run -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://host.docker.internal` |

## 3. Manual checks before the demo (10 minutes, browser DevTools)

- [ ] Application → Cookies: `ff_access` shows **HttpOnly ✓ Secure ✓ SameSite Strict**; nothing in Local Storage
- [ ] Network: no response body contains a JWT
- [ ] Console: no CSP violations on any screen
- [ ] Response headers on `/`: `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` (and HSTS on the Funnel URL)
- [ ] Copy the `ff_access` cookie, log out, replay a request with curl → 401
- [ ] curl a POST with the cookie but no `X-XSRF-TOKEN` → 400 `CSRF_FAILED`
- [ ] Change a job id in the field app URL to someone else's job → not found
- [ ] `docker compose logs api` while logging in: no password, token or cookie printed

## 4. What these tests cannot promise

Passing all of the above means every known way in that applies to this app is **tested and closed**, which is a strong, defensible position for the viva. It is not a guarantee that no bug exists anywhere: new code can add new holes, which is why the tests run on every PR, and why reviewers check the implementation rules in technical-design §6.4.
