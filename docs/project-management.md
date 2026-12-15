# Project Management Guide — FieldForce

How work is planned and tracked. Written so any member can run the project without the lead.

## 1. Work hierarchy

```
Milestone (date)            M1 Core — 17 Dec
  └ Epic (area, one owner)  E5 Field Mobile App & Reports        [type:epic]
      └ Feature             Job report                           [type:feature]
          └ Task (= 1 PR)   Report screen: notes, photos, sig    [type:task]
              └ Subtasks    checklist inside the task issue      - [ ] compress photos
```

- **Epics, features and tasks are GitHub issues** linked as **sub-issues**, so each parent shows a progress bar.
- **Subtasks are checklist items** inside a task (written by the task owner before starting).
- **One task = one branch = one PR**, closed with `Closes #N`.
- If the repo is in a GitHub **Organization**, issues also get the native **issue type** (Epic/Feature/Task). Create an `Epic` type under *Org settings → Planning → Issue types* first (Task, Bug and Feature exist by default).

## 2. Labels

| Group | Labels | Rule |
|---|---|---|
| Type | `type:epic` `type:feature` `type:task` `type:bug` `type:test` `type:security` `type:beyond-brief` | exactly one of epic/feature/task/bug |
| Area | `area:backend` `area:frontend` `area:mobile` `area:db` `area:devops` `area:docs` | one or more |
| Priority | `priority:high` `priority:medium` `priority:low` | exactly one on tasks |
| Status | `status:blocked` `status:needs-review` | temporary |
| Other | `good first issue` | small, well-defined |

## 3. Milestones

| Milestone | Due | Exit criteria |
|---|---|---|
| M0 Foundations | Sun 14 Dec | Docs merged; board ready; `docker compose up` shows Angular login calling the API, which reads a user from MySQL |
| M1 Core | Wed 17 Dec | All P0 stories demoable end to end on `main` |
| M2 Beyond the brief & Polish | Fri 19 Dec | Offline, privacy, concurrency, UX states, tests; phone demo via Tailscale verified on mobile data |
| M3 Release | Sat 20 Dec | Docs final, README verified on a clean machine, `v1.0.0` tagged, demo rehearsed |
| — Buffer | 21–22 Dec | Bug fixes only. **Feature freeze from 20 Dec 23:59.** |

## 4. Board (GitHub Projects)

Columns: **Todo → In progress → In review → Done**.

Setup once (Project → ⋯ → Workflows):
- *Auto-add to project*: filter `is:issue,pr` for this repo
- *Item closed* → Done · *Pull request merged* → Done · *Pull request opened* → In review

Useful views:
- **Board** grouped by status
- **By owner** (table, group by assignee) — the lead checks this daily
- **Milestone burndown** (Insights chart, filter by milestone)

## 5. Ownership (one area per person — defended in the viva)

> M2–M5 names are a provisional assignment; change them here and in `scripts/github/team.json` before running the bootstrap script.

| Member | Area | Tasks |
|---|---|---|
| M1 — Maaz Hameed (Lead) | Repo & GitHub setup, FastAPI and Angular scaffolds, **0001 database schema**, ProblemDetails error handlers, Docker Compose, CI, **job state machine**, status actions, **two-planner locking**, **auth & security** (login, JWT cookie, CSRF, revocation, security tests A/C), **deployment** (shared EC2 host, Tailscale sidecar, deploy workflow), release, contribution statement, demo | 26 (many are small setup tasks) |
| M2 — Amos Shahzad | **Database & core API**: seed data, Swagger, users/customers/sites/jobs APIs, status history, unit/integration tests | 11 |
| M3 — Shehzad Shafique | **Planner web UI**: shared UI kit, layout, schedule day/week, jobs/customers/sites/users screens, nginx security headers, Playwright E2E | 13 |
| M4 — Hussain Raza | **Field phone app**: my day, job detail, fail, report (photos, signature) + **report API**, **offline outbox/PWA**, authorization & input security tests, final spec, pre-demo security check | 11 |
| M5 — Moeed Zahid | **Location & monitoring**: duty + location APIs, geolocation, live map, dashboard API + screen, **privacy** jobs, logging + correlation id, login rate limiting, diagrams, README clean-machine test, demo backup laptop | 13 |

Everyone also: tests for their own services, Swagger summaries for their routes, security tests Z/D for their routes, their part of the spec.

**M4 — Hussain, first steps:**
1. Accept the GitHub invite and set up the project ([CONTRIBUTING.md](../CONTRIBUTING.md) §6).
2. Assign yourself your issues: #43, #53, #54, #83–#93, #115.
3. Start with **#85, the My day screen**, using mock data shaped like the [API contract](api-contract.md).

## 6. Who waits for whom — and how nobody does

After the lead's setup (repo + board + invites, evening of 14 Dec), **all five start the same day**. The rule that makes this possible: **build against the agreed contract, not against each other's finished code.**

### Day 1 (14 Dec, M0) — all in parallel
| Who | Does | Needs nobody because… |
|---|---|---|
| M1 | FastAPI and Angular scaffolds, **0001 schema for all tables**, Docker Compose, CI; pushes a **stub `get_current_user`** dependency (dev-only, returns a fixed test user per role) by midday | — |
| M2 | Seed data | Schema arrives with M1's 0001 |
| M3 | Shared UI kit + theme tokens from the UI design system | Mockups + design system are done |
| M4 | Field screens' components with **mock data** shaped like the API contract | API contract is fixed |
| M5 | Duty/location Pydantic models + SQL; live map component with mock positions | API contract + schema spec |

### Hard dependencies and how each is removed
| Needed by | Depends on | Unblocked by | When the real thing lands |
|---|---|---|---|
| Every API route | Auth dependency (M1) | **Stub `get_current_user`** with the same signature; real JWT version swaps in without touching anyone's routes | 15 Dec |
| Every repository | Tables (M1) | 0001 schema covers **all** tables on day 1 | 14 Dec |
| M3, M4, M5 frontends | Their APIs | **Mock services** in Angular returning API-contract-shaped data; switch to `HttpClient` when the route merges | 15–16 Dec |
| All screens | Shared UI kit (M3) | Use plain Angular Material until then; swap components in | 15 Dec noon |
| M4 "Complete job" | Status endpoints (M1) | M1 builds status endpoints **first** on 15 Dec | 15 Dec |
| M5 map popup "current job" | Jobs data (M2) | M5 writes its own join in the location repository | — |
| Testing as each role in the UI | Real login (M1, done) | Sign in with a seeded account: `admin@`, `planner@`, `usman@` and the others `@fieldforce.test`, password `Demo@12345` | 15 Dec |

### Integration rhythm
- Merge to `main` **every day**; `main` must run with `docker compose up`.
- 21:00 daily: 15-minute end-to-end click-through of whatever is merged.
- Anyone blocked > 30 min posts in the group and labels the issue `status:blocked`.

## 6b. Branches, environments and releases
Trunk-based development ([ADR-0009](adr/0009-branching-and-release-strategy.md)): feature branch per issue → `main` → `v*` tag → production. Tags planned: `v0.1.0` at M0 (walking skeleton), `v0.5.0` at M1, `v0.9.0` at M2, `v1.0.0` at M3.

## 7. Rituals

- **Stand-up** daily 10:00, 10 min (done / doing / blocked).
- **Merge daily** — `main` must run at the end of each day.
- **Milestone check** on each due date at 21:00: demo what's done on `main`, move unfinished items or cut scope.
- **Scope cuts** are decided by the lead and written in the spec ("what we'd build next").

## 8. Deployment
The lead owns deployment; every step is in [deployment-runbook.md](deployment-runbook.md). Never run commands on the shared server except through `deploy/ff.sh`.

## 9. Running the bootstrap script

```bash
gh auth login                                   # once
# fill scripts/github/team.json with GitHub usernames
python scripts/github/bootstrap.py --repo DS-fieldforce-team/fieldforce --dry-run
python scripts/github/bootstrap.py --repo DS-fieldforce-team/fieldforce
# after the first CI run on main:
python scripts/github/bootstrap.py --repo DS-fieldforce-team/fieldforce --only-protect
```
