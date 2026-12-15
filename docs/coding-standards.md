# Coding Standards — FieldForce

> The goal: code that is **correct, fast enough, easy to read, and easy to review**. A PR that follows this file should need only a logic review, not a style or structure review.
> Applies to humans and to AI assistants (Claude Code reads this through `CLAUDE.md`).

## 1. Principles (in priority order)
1. **Correct and secure** — follows the API contract, the state machine and the security rules. Never trade these for speed or brevity.
2. **Simple** — the most obvious solution that works. No clever tricks, no speculative abstractions ("we might need it later"), no unused options.
3. **Readable** — a teammate who didn't write it understands it in one pass. You must be able to explain every line in the viva.
4. **Efficient where it matters** — database round-trips, payload size and render cost. Don't micro-optimise anything else.
5. **Small** — the smallest change that fully solves the issue. One PR = one issue, ideally < 400 changed lines.

## 2. Universal rules
- **Names say what, not how:** `assign_job`, `pending_reports`, `isOverdue` — not `handle`, `data`, `temp`, `flag2`.
- **Functions do one thing**, ≈ 40 lines max; extract a helper when a block needs a comment to explain *what* it does.
- **No duplication:** the second time you copy logic, move it to a shared function (`services/`, `shared/`). The third time is a review rejection.
- **No dead code:** no commented-out code, unused imports, unused variables, `print`/`console.log`, or TODOs without an issue number (`# TODO(#57): …`).
- **No magic values:** constants with names (`PING_INTERVAL_SECONDS = 30`), config from settings, enums for statuses and roles.
- **Fail loudly and early:** validate input at the edge (Pydantic / Angular form validators), raise domain errors, never swallow exceptions (`except Exception: pass` is forbidden).
- **Comments explain *why*,** not what. Public functions get a one-line docstring/JSDoc.
- **Follow the existing pattern** in the codebase before inventing a new one. If the pattern is wrong, fix it everywhere in a separate PR.

## 3. Backend (Python / FastAPI)
**Structure**
- Routes: parse input → call one service method → return a response model. No SQL, no business rules, ≈ 15 lines.
- Services: business rules, state machine, transactions. No SQL, no FastAPI imports (`Request`, `Response`).
- Repositories: SQL only, one method per query, returning Pydantic models — never raw rows or dicts.

**Typing and style**
- Type hints on every function signature and return; `mypy` must not report new errors in touched files.
- Pydantic models: `model_config = ConfigDict(extra="forbid")` on inputs (rejects unknown fields, prevents mass assignment); separate `XxxCreate`, `XxxUpdate`, `XxxOut` models.
- Use `Enum`s (`JobStatus`, `Role`) — never compare raw strings.
- Ruff clean (`ruff check`, `ruff format`); imports sorted.

**Database performance (the main thing reviewers check)**
- **No N+1 queries:** never query inside a loop. Fetch related data with a `JOIN` or one `WHERE id IN :ids` query.
- **Select only needed columns** — no `SELECT *` in repository queries.
- **Every list endpoint is paginated** (`LIMIT :limit OFFSET :offset`, default 20, max 100) and has a stable `ORDER BY`.
- **Filter and aggregate in SQL**, never in Python (dashboard counts are `COUNT(*) … GROUP BY`, not `len(list)`).
- Queries that filter or sort on a column must be covered by an index (technical-design §5); add one in a migration if not.
- Multi-table writes run in **one transaction** (`async with uow:`).
- Any `UPDATE users` that changes `password_hash`, `role` or `is_active` also sets `token_version = token_version + 1` in the same statement, so the change and the sign-out happen together (`tests/unit/test_user_sql_revokes_tokens.py` fails if it is missing).
- Use the shared async connection pool; never create a connection per call.

**Async**
- `async def` all the way; never call blocking I/O (`time.sleep`, `requests`, file reads of uploads, Pillow on large images) directly in a route — use `asyncio.to_thread` for CPU/blocking work.

**Errors**
- Raise domain exceptions (`NotFoundError`, `InvalidTransitionError`, `ConcurrencyError`, `ForbiddenError`); handlers map them to ProblemDetails. Never return error dicts by hand.
- Any endpoint that changes a job takes the job's `version` and updates only `WHERE id = :id AND version = :version`. If 0 rows change, raise `ConcurrencyError` with the job's current state (pattern: `app/repositories/sql_job_status.py`, `JobService._require_saved`).

## 4. Frontend (Angular)
**Structure**
- Standalone components, `ChangeDetectionStrategy.OnPush` on every component, signals for state, `inject()` for DI.
- Components render; **services** fetch and hold state. No `HttpClient` in components.
- Feature code stays in its feature folder; reuse `shared/` components (async-state, status-chip, confirm-dialog, map) — never rebuild them.

**Performance**
- `@for` with `track item.id` on every list.
- Lazy-load every feature route.
- Unsubscribe automatically: `takeUntilDestroyed()` or the `async` pipe / signals — no manual `subscribe` without teardown.
- Debounce search inputs (300 ms); polling (map, 15 s) stops when the tab is hidden or the component is destroyed.
- Compress photos before upload (≤ 1600 px); never hold large base64 strings in component state.

**Quality**
- Strict TypeScript; no `any` (use proper interfaces generated from the API contract).
- All colours, spacing and fonts from design tokens — no hard-coded hex values or pixel font sizes.
- Every data view uses `<app-async-state>` (loading / empty / error).
- ESLint + Prettier clean.

## 5. Tests
- New logic → tests in the same PR: happy path, the main failure path, and one edge case.
- Test behaviour through public methods, not private helpers.
- Tests are deterministic: no real time (`freezegun` / fake clock), no network, no order dependence.
- Name tests as sentences: `test_completed_job_cannot_be_started`.

## 6. Self-review before opening a PR (mandatory, including for AI-written code)
Run through this list and fix anything that fails **before** asking for review:

- [ ] The diff only contains changes for this issue (no unrelated formatting or renames).
- [ ] Lint, format, type check, tests and build pass locally (commands in `CLAUDE.md` §3).
- [ ] No N+1 queries, no `SELECT *`, list endpoints paginated, new filters indexed.
- [ ] New route has auth, role, CSRF and ownership checks + a security test.
- [ ] No duplication with existing code; shared helpers reused.
- [ ] No dead code, debug output, `any`, magic values or TODOs without an issue number.
- [ ] Names are clear; functions are short; comments explain why.
- [ ] Error cases return the right ProblemDetails code; UI shows loading/empty/error.
- [ ] Docs updated if behaviour or the API changed (`api-contract.md`, spec, ADR).
- [ ] `git status` shows no secrets or ignored files staged.
- [ ] I can explain every line of this PR.

## 7. What reviewers focus on (so authors can pre-empt it)
1. Correctness against the issue's acceptance criteria and the state machine.
2. Security (auth, ownership, CSRF, input validation).
3. Database efficiency (queries, indexes, transactions).
4. Layering (nothing in the wrong layer).
5. Tests cover the change.

Style is not reviewed — Ruff, ESLint and Prettier decide it.
