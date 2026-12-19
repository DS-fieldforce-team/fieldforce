# Demo Script & Test Plan — FieldForce

Target length **8 minutes** (limit 5–10). Each member presents their own area — that is what the viva marks.

## Before the demo (T-30 min)
Full laptop-and-phone preparation, commands, fallbacks and reset: [demo-backup.md](demo-backup.md).

- [ ] Lead laptop: power plugged in, sleep disabled, `docker compose up -d`, `tailscale funnel --bg 80`
- [ ] Open the Funnel URL on **a phone on mobile data**: login works, location permission granted, camera works
- [ ] Backup laptop running the same, URL ready
- [ ] Seed data fresh: `docker compose down -v && docker compose up -d` (resets demo data)
- [ ] Browser tabs: dashboard, schedule, map, Swagger, GitHub repo (Insights → Contributors)
- [ ] Phone logged in as `usman@fieldforce.test`
- [ ] **Laptop also uses the Tailscale link** (not localhost) for the whole demo; do not log out during the demo (it ends every session, including the phone's)

## Run sheet

| Time | Presenter | Show |
|---|---|---|
| 0:00 | Maaz | Problem in one sentence; architecture diagram; repo: board, PRs, CI checks, commit history per member |
| 1:00 | Maaz | Login as planner → lands on dashboard; login as field staff on phone → lands on My day; wrong password; role blocked (Swagger 403) |
| 2:00 | M3 | Schedule day view: unassigned lane → create job → assign to Usman; week view |
| 3:00 | M1 | **Two planners:** two browsers edit the same job → second gets "changed by …, Reload"; Swagger: try to start a Completed job → 409 |
| 4:00 | M5 | Phone: go **On duty** → planner live map shows Usman; dashboard counters |
| 5:00 | M4 | Phone: open job → Start → report: notes, photo, signature → Submit & complete. **Offline:** airplane mode, submit, see "1 pending", back online → sent |
| 6:30 | M2/M3 | Planner job detail: status history timeline, photos, signature; dashboard "completed today" went up |
| 7:00 | M5 | Privacy: go Off duty → pings stop; show 403 NOT_ON_DUTY in Swagger; retention + auto-close settings |
| 7:30 | Maaz | `docker compose up` from README, Swagger, tests in CI; what we'd build next |

## Manual test checklist (run at every milestone)

**Security:** run the 10-minute checklist in [security-test-plan.md §3](security-test-plan.md)

**Auth & roles**
- [ ] Each role lands on the right page
- [ ] FieldStaff calling a planner endpoint → 403
- [ ] Deactivated user cannot log in, and an already-open session of that user gets 401 on the next click
- [ ] Logout → re-using the old cookie (copied from DevTools) is rejected
- [ ] DevTools → Application: `ff_access` cookie is HttpOnly; nothing in localStorage
- [ ] POST without `X-XSRF-TOKEN` (e.g. curl with the cookie) → 400 CSRF_FAILED
- [ ] No CSP errors in the console

**Jobs & state**
- [ ] Create → Assign → Start → Complete with report
- [ ] Start → Fail requires reason
- [ ] Completed job cannot be started (UI hides action; API returns 409)
- [ ] Concurrent edit → 409 with reload message
- [ ] History shows every change with who/when

**UI quality (every screen)**
- [ ] Loading, empty and error states (stop the API container to test error)
- [ ] Confirm on delete/deactivate/fail
- [ ] Snackbar on save
- [ ] Server validation errors appear on the right field
- [ ] Field screens at 360 px, one-handed, tap targets ≥ 48 px

**Location & privacy**
- [ ] Off duty → no pings sent (check network tab) and server rejects pings
- [ ] Map shows only on-duty staff

**Offline**
- [ ] Report submitted offline is sent once when back online (no duplicate)

**Run from scratch**
- [ ] Fresh clone on another laptop → README steps → app works
