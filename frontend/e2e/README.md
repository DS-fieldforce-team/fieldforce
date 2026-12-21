# E2E tests

Playwright-driven browser tests that cover the happy path from
[docs/backlog.md line 184](../../docs/backlog.md): planner logs in and
assigns a job, field staff logs in and sees today.

## Run locally

```bash
# 1. From the repo root — start the stack. The tests need the API, the DB,
#    and the web container with its nginx serving the built SPA.
docker compose up --build

# 2. In another terminal, from frontend/:
npm ci
npm run e2e:install   # downloads a Chromium (first run only, ~130 MB)
npm run e2e           # runs every *.spec.ts in e2e/
```

The HTML report lands in `playwright-report/`; open `index.html` to see the
timeline, screenshots, and (on failures) the trace.

## Point at a hosted environment

`E2E_BASE_URL` overrides the default `http://localhost:${WEB_PORT:-80}`:

```bash
E2E_BASE_URL=https://ff.your-tailnet.ts.net npm run e2e
```

## Why only two tests

The AC is "one happy path". Completing a job from the field UI needs a photo
upload and a signature on a `<canvas>`, both doable in Playwright but a step
beyond the smoke test the backlog called for. The two tests here already
exercise login (cookie, CSRF), the shell, the Jobs API, the Users API (for
the assign picker), the role-based redirect, and MatDialog + snackbar — if
any of those break, one of these fails.

## Seeded accounts

Both tests sign in with the seed accounts listed in
[.env.example](../../.env.example): `planner@fieldforce.test` and
`usman@fieldforce.test`, password `Demo@12345`. If you have reseeded the DB
with different credentials, edit `helpers.ts` or set your own via test env.
