# ADR-0003: JWT in an HttpOnly cookie, with CSRF protection and server-side revocation

- **Status:** Accepted (revised 13 Dec 2026 after security review — replaces "JWT in localStorage"; implementation updated 14 Dec for FastAPI)
- **Date:** 2026-12-13
- **Deciders:** Maaz Hameed (owner of auth), team
- **Owner / viva:** M1 — Maaz

## Context
The brief requires token authentication with roles enforced on the server for every request. Clients are the Angular SPA (desktop) and the same app on phones. Everything is served from **one origin** (nginx serves Angular and proxies `/api`), both locally and through Tailscale Funnel.

Risks we must handle:
1. **Token theft by XSS.** A token in `localStorage` can be read by any injected script.
2. **CSRF.** If the token is in a cookie, the browser sends it automatically, so another site could trigger requests.
3. **No way to revoke a JWT.** A stolen token, a demoted planner or a deactivated user would stay valid until expiry.
4. **Weak validation defaults** (accepting other algorithms, long clock skew, missing issuer/audience checks).
5. **Images.** `<img src>` cannot send an `Authorization` header, so protected photos would fail with 401.

## Decision

**Transport and storage**
- `POST /api/auth/login` returns the JWT **only as a cookie**: `ff_access`; `HttpOnly; Secure; SameSite=Strict; Path=/api; Max-Age=28800` (8 h). The token never appears in the response body or in JavaScript.
- Angular learns who is logged in from `GET /api/auth/me` on app start (it cannot read the cookie).
- `<img src="/api/files/…">` works because the browser sends the cookie automatically.

**CSRF protection (two layers)**
- `SameSite=Strict` — the browser does not send the cookie on requests started from other sites.
- **Anti-forgery token (double-submit):** the API sets a readable, random, HMAC-signed `XSRF-TOKEN` cookie; Angular's built-in `HttpClient` XSRF support copies it into the `X-XSRF-TOKEN` header on every POST/PUT/PATCH/DELETE; the `verify_csrf` dependency rejects state-changing requests whose header doesn't match the cookie or whose signature is invalid (`400 CSRF_FAILED`).
- Requests that authenticate with an `Authorization: Bearer` header (Swagger, scripts, tests) skip the CSRF check, because a malicious site cannot set that header.

**Revocation**
- `users.token_version` (int). The token carries it as claim `tv`.
- On every request, the `get_current_user` dependency loads `is_active`, `role` and `token_version` for the user (one indexed query) and rejects the token if the user is inactive or `tv` ≠ `token_version`. The **role from the database** is used, not the role in the token.
- `token_version` is incremented on **logout, password reset, role change and deactivation** → old tokens stop working immediately. (Logout therefore signs the user out on all devices — accepted and documented.)

**Validation settings (explicit, never defaults)**
```python
payload = jwt.decode(
    token, settings.jwt_secret,
    algorithms=["HS256"],                 # never read the algorithm from the token
    audience=settings.jwt_audience, issuer=settings.jwt_issuer,
    leeway=60,                            # 1 minute clock skew
    options={"require": ["exp", "iat", "sub", "tv"]},
)
```
- The API **refuses to start** if `JWT_SECRET` is missing, shorter than 32 bytes, or still the `.env.example` placeholder (a pydantic-settings validator).

**Supporting controls**
- bcrypt password hashing (cost 12).
- Rate limit 5/min per IP on `login` and `reset-password`; generic `401 INVALID_CREDENTIALS` for every login failure.
- Security headers from nginx: Content-Security-Policy (`script-src 'self'`), `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, HSTS on HTTPS.
- The request logger never logs `Authorization` or `Cookie` headers.
- Angular: no `innerHTML` with user data, no `bypassSecurityTrust*`.

## Alternatives considered
- **JWT in localStorage + Authorization header** (original choice) — simplest, no CSRF, but any XSS steals the session, and images need extra work. Rejected after review.
- **Access token in memory + refresh token in HttpOnly cookie** — strongest pattern, but needs refresh rotation and reuse detection; about one extra day. Listed under "next month".
- **Server-side sessions (cookie auth without JWT)** — also valid; we keep JWT because it lets Swagger and tests use Bearer headers with the same validation.
- **A ready-made auth library (fastapi-users)** — less code, but hides the security logic each of us must explain in the viva, and assumes an ORM.

## Consequences
- One extra DB lookup per request (indexed by primary key; negligible at our scale).
- Angular must use relative URLs (`/api/...`) so the XSRF header is added; the dev server proxies `/api` to keep one origin.
- `Secure` cookies work on `http://localhost` (browsers treat localhost as secure) and on the Funnel HTTPS URL; they will **not** work on a plain-HTTP LAN IP — which we don't use.
- The offline outbox replays with the cookie automatically; if the session expired meanwhile, items stay queued and the user is asked to log in again.

## Viva checklist (owner must be able to answer)
- Why HttpOnly? → JavaScript, including injected scripts, can't read the token.
- Why is SameSite=Strict not enough alone? → Defence in depth; older browsers and same-site subdomain attacks.
- How does logout actually invalidate a JWT? → `token_version` bump checked on every request.
- What stops an `alg: none` token? → `algorithms=["HS256"]` passed to `jwt.decode`; the token's own header is never trusted.
- What happens if someone forgets to set the key? → The API refuses to start.
