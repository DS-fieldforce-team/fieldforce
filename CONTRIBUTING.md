# Contributing to FieldForce

This is how we work. Follow it and you can pick up any issue without asking the lead.

## 0. Branching model
Trunk-based: one short-lived branch per issue → PR → `main` (always runnable) → release tag `v*` → production. No `dev`/`staging` branches. Why: [ADR-0009](docs/adr/0009-branching-and-release-strategy.md).

## 1. The loop (every task)

1. **Pick an issue** on the Project board that is assigned to you (or ask in the group to take one). Move it to **In progress**.
2. **Branch from the latest `main`:**
   ```bash
   git checkout main && git pull
   git checkout -b feat/42-job-state-machine
   ```
   Branch name: `<type>/<issue-number>-<short-kebab-name>` — types: `feat`, `fix`, `docs`, `chore`, `test`, `refactor`, `ci`.
3. **Commit small and often**, with [Conventional Commits](https://www.conventionalcommits.org):
   ```
   feat(jobs): enforce Started → Completed transition
   fix(field): keep signature after rotation
   docs(spec): add privacy answer
   ```
   Format: `type(scope): imperative summary` (≤ 72 chars). Scopes: `auth, users, customers, sites, jobs, schedule, field, report, location, map, dashboard, db, ci, docker, docs`.
4. **Push and open a PR** into `main`. Fill in the template. Put `Closes #42` in the description.
5. **Wait for CI to be green.** A review is not required; ask for one when you want a second pair of eyes.
6. **Squash-merge** (the PR title becomes the commit, so it must be a Conventional Commit). Delete the branch.
7. The issue closes automatically and moves to **Done**.

> ⚠️ **Commit from your own GitHub account, on your own machine.** The examiner reads the commit history; the viva marks are individual.

## 2. Pull request rules

- One PR = one issue. Aim for **< 400 changed lines**. Big feature → several PRs.
- Run the app and your tests before you push. The pre-push check runs lint and tests and stops the push if they fail.
- Before merging, check your own diff: it works (run it if UI), layering respected, no secrets, tests for logic, docs updated, UI has loading/empty/error states.
- The **author** merges, once CI is green.
- Never push directly to `main` (branch protection blocks it anyway).

## 3. Definition of Done

A task is done only when:
- [ ] Acceptance criteria in the issue are met
- [ ] Code builds, lint passes, tests pass in CI
- [ ] New logic has unit tests (state machine, services, validators)
- [ ] API change → Swagger updated (XML comments) and `docs/api-contract.md` updated
- [ ] UI → loading / empty / error states, confirm on destructive actions, success snackbar, works at 360 px wide
- [ ] Schema change → new migration file (never edit an old one)
- [ ] No secrets, no `console.log`, no commented-out code
- [ ] New route → it has auth, role and CSRF dependencies, and a security test (see `docs/security-test-plan.md`)
- [ ] CI green and merged; issue closed

## 4. Code style

**Backend (Python)**
- `ruff check --fix` and `ruff format` before commit (the pre-commit hook does this). Type hints on every function.
- Routes are thin: validate (Pydantic), run auth dependencies, call a service, return a model. No SQL in routes or services.
- **SQL only in `app/repositories/`**, written by hand with `text()` and bound parameters (`:name`). Never f-strings in SQL. Never import `sqlalchemy.orm` (CI fails the build).
- Raise domain exceptions (`NotFoundError`, `InvalidTransitionError`, `ConcurrencyError`); the exception handlers turn them into ProblemDetails.
- `async def` all the way down; never call blocking I/O inside a route.

**Frontend (Angular)**
- Standalone components, signals, `inject()`.
- ESLint + Prettier (pre-commit hook).
- Feature folders under `features/`; shared UI under `shared/`. Do not import one feature from another.
- Use the shared `async-state`, `status-chip`, `confirm-dialog` components — do not reinvent them.

## 5. Database changes

Add `backend/migrations/versions/NNNN_short_description.py` with the next free number (`revision = "NNNN"`, `down_revision` = the previous one), writing raw SQL in `op.execute()`. Announce it in the group chat, because two PRs with the same number will clash.

## 6. Local setup

See the [README](README.md). Short version:
```bash
cp .env.example .env      # fill in values
docker compose up --build # web: http://localhost  · swagger: http://localhost/swagger
```
Turn on the commit checks once per clone: `cd backend && uv sync`, then `cd ../frontend && npm ci`. Git then rejects a bad commit message, formats staged files, and runs lint and tests before every push.

For fast frontend work, run `npm start` in `frontend/` (proxy to the API is configured in `proxy.conf.json`). It needs the API on port 8000: the README section "Running parts locally" shows how to start it, and where the `.env` values come from (set `JWT_SECRET` and the database password first; `.env` is never committed).

## 7. Which address to open (cookies, GPS, camera)

Login uses an HttpOnly cookie, and the browser keeps cookies **per address**. Phones also only allow GPS, camera and `Secure` cookies on **HTTPS**.

| Situation | Open | Why |
|---|---|---|
| Coding with `npm start` | `http://localhost:4200` | Dev proxy forwards `/api`, so the browser sees one address |
| Coding with `docker compose up` | `http://localhost` | nginx serves the app and `/api` |
| Testing on a phone | Your own `tailscale funnel` HTTPS link | Phones need HTTPS for GPS, camera and the `Secure` cookie |
| Demo | The Tailscale link on **every** device (laptop and phone) | One address, no surprise logouts |

Rules:
- **Always call the API with relative URLs (`/api/...`)**, never `http://localhost:8000/...`. A full URL counts as another site: the cookie isn't sent and Angular won't add the CSRF header.
- Use `localhost`, never `127.0.0.1` — the browser treats them as different addresses.
- **Never open the app on a phone through a Wi-Fi/LAN IP** (`http://192.168.x.x`). It loads, but over plain HTTP the login cookie isn't saved (401 on the next click) and GPS and camera are blocked.
- Use `localhost` for everyday coding, not Tailscale: it's faster, works offline, and Funnel makes your laptop's app **public to anyone with the link**. Run `tailscale funnel reset` when you finish phone testing.
- Having `localhost` and the Tailscale link open at the same time (two browsers or two tabs) is fine: each address has its own cookies, so log in once in each.
- **Logging out in one ends all your sessions** (by design: logout bumps `token_version`). Just log in again.
- If you suddenly look logged out, check the address bar before debugging — you probably switched address.
- These rules are also **enforced**: lint + CI reject hard-coded `localhost` URLs, Docker and `ng serve` are bound to localhost only, and the field app warns if it isn't on HTTPS (technical-design §2).

## 8. Asking for help

Stuck for more than 30 minutes → post in the group with the issue link, what you tried, and the error. Add label `status:blocked` to the issue.

## 9. Daily stand-up (10 min, 10:00)

Each person: done yesterday · doing today · blocked by. The lead updates the board after.
