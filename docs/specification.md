# System Specification — FieldForce

> Submitted deliverable for DI-322 Project 3. Covers what the handout requires: scope and out-of-scope, the data model and job state diagram, the screen list with wireframes, the privacy answer, the other open problems, and what we would build next.
> Implementation review — 19 Dec 2026. Update this file in the same PR as any change in behaviour.

---

## 1. What the system does

FieldForce lets an office **plan** jobs for field staff, lets staff **carry out and record** those jobs on their phones, and lets the office **watch** progress live. A job has one date and at most one assignee. It can stay unassigned until a planner allocates it.

## 2. Users and roles

| Role | Uses | Can | Cannot |
|---|---|---|---|
| **Admin** | Web | Everything a Planner can, plus manage users and roles | — |
| **Planner** | Web | Manage customers, sites, jobs; assign; see schedule, map, dashboard | Manage users; record reports |
| **FieldStaff** | Phone (responsive web) | See **own** jobs; start/complete/fail own jobs; submit reports; go on/off duty | See other staff's jobs or locations; any planning |

Protected endpoints check the current user and apply role or ownership rules. Login, health checks and the development token exchange are public. The role is read from the database on every request, so a role change or deactivation takes effect immediately. Login sets the token in an HttpOnly cookie with CSRF protection (ADR-0003).

## 3. Scope

**Implementation status on 19 December**

The scope below describes the target. The following differences affect what can be demonstrated from this revision.

| Area | Delivered behavior | Reason for the difference |
|---|---|---|
| Sign-in, dashboard, map | Sign-in, counters, attention list and location updates use the API. The map polls while visible. | Polling keeps the browser and server simple for this release. |
| Office jobs, customers and sites | The office job list and customer/site screens use the shared mock providers. Title search filters the loaded page. Changes made with a mock disappear on refresh. | The team built the screens against the agreed contract while the corresponding HTTP adapters were pending. The jobs list endpoint has no title search parameter. |
| Schedule and administration | Schedule and Users currently have placeholder routes. The planner job form and detail timeline are design targets. The corresponding API operations can be exercised in Swagger. | Server work landed before the remaining office screens. Use a seeded assignment or create one through the API for a field demo. |
| Field jobs | My day, details, failure, reports and pending uploads share the guarded `/field/today` route. Jobs and duty use the field HTTP service. | One parent view keeps the duty and location watch alive when switching between tasks. A worker sees only jobs returned by `/api/jobs/mine`. The office mock cannot create a real assignment. |
| Field date | The phone requests its local calendar date. The server checks the business date on start. | The pilot assumes devices use Asia/Karachi. A phone set to another time zone can select a different date near midnight. |

**Deployment boundary.** Local Compose serves the web app on localhost. Phones need the team's HTTPS endpoint for secure cookies, camera access and GPS. The deployment checklist in [the security test plan](security-test-plan.md) tracks header and browser checks separately because a production build alone cannot verify the deployed proxy.

**In scope**
- Login with role-based landing page
- Management of users, customers, sites (with map pin)
- Job creation, assignment, status flow, status history
- Planner day view and week view, with an unassigned-jobs lane
- Live map of on-duty staff and their current job
- Dashboard: completed today, in progress, overdue, unassigned
- Field app: today's ordered jobs, job detail, start/complete/fail, report (notes, photos, signature)
- On-duty / off-duty with location pings only while on duty
- Offline queue for reports and status changes
- Optimistic concurrency for job edits/assignment
- Swagger, Docker Compose, CI

**Deliberately out of scope**
Skills matching, route optimisation, billing, multi-tenant companies, push notifications, native apps, multi-day or multi-person jobs, customer portal, real-time websockets (we poll — see ADR-0005).

## 4. Assumptions

1. Single company, single time zone (Asia/Karachi). All timestamps stored in **UTC**.
2. Staff use a modern mobile browser with GPS and camera, served over **HTTPS** (required by browsers for both).
3. "Today's jobs in the order they should be done" = ordered by **window start, then Urgent, High, Normal, Low, then job ID**. The ID breaks ties so repeated requests show the same order.
4. A job is **overdue** when its window end has passed and it is not `Completed` or `Failed`.
5. Photos ≤ 5 MB each, max 5 per report, JPEG/PNG only; signature is a PNG.
6. While on duty, the phone sends a position at most once every **30 seconds**, subject to permission and available readings.

## 5. Data model

### 5.1 Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ JOBS : "assigned to"
    USERS ||--o{ JOB_STATUS_HISTORY : "changed by"
    USERS ||--o{ LOCATION_PINGS : sends
    USERS ||--o{ DUTY_SESSIONS : has
    CUSTOMERS ||--o{ SITES : owns
    SITES ||--o{ JOBS : "location of"
    JOBS ||--o{ JOB_STATUS_HISTORY : has
    JOBS ||--o{ JOB_ACTION_REQUESTS : records
    USERS ||--o{ JOB_ACTION_REQUESTS : requests
    JOBS ||--o| JOB_REPORTS : has
    JOB_REPORTS ||--o{ JOB_REPORT_PHOTOS : has

    USERS {
        int id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        enum role "Admin|Planner|FieldStaff"
        bool is_active
        int token_version "revokes old tokens"
        datetime created_at
    }
    CUSTOMERS {
        int id PK
        varchar name
        varchar contact_name
        varchar phone
        varchar email
    }
    SITES {
        int id PK
        int customer_id FK
        varchar name
        varchar address
        decimal latitude
        decimal longitude
    }
    JOBS {
        int id PK
        varchar title
        text description
        int site_id FK
        date job_date
        time window_start
        time window_end
        enum priority "Low|Normal|High|Urgent"
        int assigned_to FK "nullable"
        enum status
        varchar failure_reason
        int version "optimistic lock"
    }
    JOB_STATUS_HISTORY {
        bigint id PK
        int job_id FK
        enum old_status "nullable"
        enum new_status
        int changed_by FK
        datetime changed_at
        varchar note
    }
    JOB_ACTION_REQUESTS {
        char client_request_id PK
        int user_id FK
        int job_id FK
        enum action
        enum result_status
        varchar failure_reason
        datetime created_at
    }
    JOB_REPORTS {
        int id PK
        int job_id FK "unique"
        text notes
        varchar signature_path
        varchar client_request_id UK "idempotency"
        datetime submitted_at
    }
    JOB_REPORT_PHOTOS {
        int id PK
        int report_id FK
        varchar file_path
    }
    LOCATION_PINGS {
        bigint id PK
        int user_id FK
        decimal latitude
        decimal longitude
        decimal accuracy_m "nullable"
        datetime recorded_at
    }
    DUTY_SESSIONS {
        int id PK
        int user_id FK
        datetime started_at
        datetime ended_at "nullable"
    }
```

### 5.2 Design decisions

| Decision | Reason |
|---|---|
| `JOB_STATUS_HISTORY` is **insert-only** | The brief says the trail is never overwritten. Current status is also stored on `JOBS` for fast queries; both are written in **one transaction**. |
| `version` column on `JOBS` | Optimistic concurrency for the two-planner problem (§9.3). |
| `JOB_REPORT_PHOTOS` separate table | A report has one or more photos. |
| `client_request_id` on reports | Idempotency: an offline retry can never create a duplicate report (§9.2). |
| `JOB_ACTION_REQUESTS` table | Idempotency for start/complete/fail: the first answer is stored with its `client_request_id`, written in the same transaction as the status change, and a retry gets that answer back (§9.2). |
| `DUTY_SESSIONS` table (added) | The server can reject pings when no duty session is open, and we can show hours on duty. Justifies the privacy rule (§9.1). |
| Files on disk, path in DB | Keeps MySQL small; files live in a Docker volume. |
| Soft-deactivate users (`is_active`) | Users referenced by history must never be deleted. |
| `token_version` on users (added) | Lets the server revoke all of a user's tokens at once (logout, password reset, role change, deactivation). See ADR-0003. |
| Customers/sites with jobs cannot be deleted | Delete returns 409 with a clear message; keeps history intact. |

## 6. Job state diagram

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Assigned : assign (Planner)
    Assigned --> Assigned : reassign (Planner)
    Assigned --> Created : unassign (Planner)
    Assigned --> Started : start (assigned FieldStaff)
    Started --> Completed : complete + report (FieldStaff)
    Started --> Failed : fail + reason (FieldStaff)
    Completed --> [*]
    Failed --> [*]
```

**Rules enforced by the API** (`JobStateMachine` in the service layer):

| From | Action | To | Who | Extra rule |
|---|---|---|---|---|
| Created | assign | Assigned | Planner/Admin | staff must be active FieldStaff |
| Assigned | reassign | Assigned | Planner/Admin | — |
| Assigned | unassign | Created | Planner/Admin | — |
| Assigned | start | Started | the assigned staff only | must be on duty; job date = today |
| Started | complete | Completed | the assigned staff only | a report must exist (≥1 photo + signature) |
| Started | fail | Failed | the assigned staff only | reason required (min 5 chars) |
| Completed / Failed | anything | — | — | **rejected with 409** `INVALID_TRANSITION` |

Any other transition returns **409 Conflict** with `{ code: "INVALID_TRANSITION", from, to }`.

## 7. Screens

### 7.1 Screen list

The wireframes and screen list identify the intended flows. Section 3 records which screens are connected.

**Field workflow.** The worker opens a job by tapping its title or View current job. Only an assigned job may start. The phone also blocks a second start while a job is in progress. Mark as failed requires a category, at least five trimmed characters of detail and confirmation. The combined reason may contain up to 500 characters.

To complete a started job, the worker enters notes, takes or selects one to five photos and draws the customer's signature. The phone reduces each photo to at most 1600 pixels on the longest edge. The server verifies the actual format, limits each file to 5 MB and 25 megapixels, and re-encodes it under a generated name. This keeps client filenames out of storage paths. Photos and signatures require authentication. An unrelated worker receives 404 for private report data and 403 for job details or history.

Submission stores the report before requesting completion. The two calls use separate IDs so a dropped reply can be retried without creating another report or status event.

| # | Screen | Role | Purpose |
|---|---|---|---|
| S1 | Login | All | Sign in; redirect to the role's landing page |
| S2 | Dashboard | Planner, Admin | Four counters + today's problem jobs (landing page) |
| S3 | Schedule — Day view | Planner | Rows = staff, columns = hours; unassigned lane on top; drag or click to assign |
| S4 | Schedule — Week view | Planner | Rows = staff, columns = 7 days; job chips coloured by status |
| S5 | Job list | Planner | Filter by date range, status, staff; search |
| S6 | Job form | Planner | Create/edit job; assign staff; shows conflict message on 409 |
| S7 | Job detail | Planner | All fields, status history timeline, report (photos, signature) |
| S8 | Live map | Planner | On-duty staff markers with current job; last-seen time |
| S9 | Customers | Planner | List + create/edit/delete |
| S10 | Sites | Planner | List + form with map pin picker |
| S11 | Users | Admin | List + create/edit/deactivate, set role |
| F1 | My day | FieldStaff | Today's jobs in order; on/off duty toggle; offline banner (landing page) |
| F2 | Job detail | FieldStaff | Site, contact (tap to call), directions link, description; big action buttons |
| F3 | Fail job | FieldStaff | Reason picker + free text |
| F4 | Job report | FieldStaff | Notes, photo capture, signature pad, submit |
| F5 | Pending uploads | FieldStaff | What is queued offline and its retry state |

### 7.2 Wireframes

Low-fidelity sketches below. High-fidelity mockups of the main screens: [FieldForce UI mockups](https://claude.ai/artifact/FD77kPLPSfxMMYTqMkpR6c), exported as images to [`docs/diagrams/wireframes/`](diagrams/README.md). Visual rules: [ui-design-system.md](ui-design-system.md).

**S3 — Schedule, day view (desktop)**
```
┌──────────────────────────────────────────────────────────────────┐
│ FieldForce   Dashboard  Schedule  Jobs  Map  Customers  Users  ⏻ │
├──────────────────────────────────────────────────────────────────┤
│ ◀ Mon 15 Dec 2026 ▶      [Day | Week]           [+ New job]      │
├────────────┬───────┬───────┬───────┬───────┬───────┬───────┬─────┤
│            │ 08:00 │ 09:00 │ 10:00 │ 11:00 │ 12:00 │ 13:00 │ ... │
├────────────┼───────┴───────┴───────┴───────┴───────┴───────┴─────┤
│ UNASSIGNED │ [!AC repair – Gulberg]   [Inspection – DHA]         │
├────────────┼─────────────────────────────────────────────────────┤
│ Usman      │ [■ Started: Pump check ]     [□ Assigned: Survey ]   │
│ Hira       │        [✓ Completed: Meter]                         │
│ Ali        │                              (no jobs)              │
└────────────┴─────────────────────────────────────────────────────┘
```

**F1 — My day (phone, 360 px)**
```
┌─────────────────────────┐
│ My day · Mon 15 Dec     │
│ ┌─────────────────────┐ │
│ │ ● ON DUTY      [Off]│ │
│ └─────────────────────┘ │
│ ⚠ Offline – 1 pending   │
│ ┌─────────────────────┐ │
│ │ 1  09:00–10:00  HIGH│ │
│ │ Pump check          │ │
│ │ Nishat Mills, Lahore│ │
│ │ ■ Started         ▶ │ │
│ └─────────────────────┘ │
│ ┌─────────────────────┐ │
│ │ 2  11:00–12:00      │ │
│ │ Site survey         │ │
│ │ □ Assigned        ▶ │ │
│ └─────────────────────┘ │
│                         │
│  [   START NEXT JOB   ] │  ← thumb zone
└─────────────────────────┘
```

**F4 — Job report (phone)**
```
┌─────────────────────────┐
│ ← Report · Pump check   │
│ Notes                   │
│ ┌─────────────────────┐ │
│ │                     │ │
│ └─────────────────────┘ │
│ Photos (1 required)     │
│ [📷 +] [img] [img]      │
│ Customer signature      │
│ ┌─────────────────────┐ │
│ │   ~~~sign here~~~   │ │
│ └─────────────────────┘ │
│ [Clear]                 │
│  [ SUBMIT & COMPLETE ]  │
└─────────────────────────┘
```

### 7.3 Interface rules (from the brief)

- The design calls for every data screen to have **loading** (skeleton), **empty** (message + action), **failed** (message + Retry) states — implemented once as a shared `<app-async-state>` component.
- Every delete/deactivate/fail action opens a **confirm dialog**.
- Every save shows a **snackbar** "Saved".
- Forms validate on the client; server `400` errors are mapped to fields by name (`errors.title[0]` → title field).
- One status-chip component and colour per status: Created grey, Assigned blue, Started amber, Completed green, Failed red.
- Field screens: primary action at the bottom (thumb zone), buttons ≥ 48 px tall, text ≥ 16 px, contrast WCAG AA.

## 8. Dashboard definitions (computed on the server)

| Figure | Definition (date = today, Asia/Karachi) |
|---|---|
| Completed today | status = Completed and completed today |
| In progress | status = Started |
| Overdue | job_date ≤ today, window end passed, status not Completed/Failed |
| Not yet assigned | status = Created and job_date ≥ today |

## 9. Open problems from the brief — our answers

### 9.1 Privacy

- **What we collect:** latitude, longitude, accuracy and timestamp, **only during a duty session**. Nothing else (no speed, no history of apps, no background tracking when the tab is closed). A ping is stored in the same SQL statement that checks the duty session is open, so going off duty between the check and the insert cannot leave a ping behind. Times are stored in UTC.
- **Who can see it:**
  - **Planners and Admins** see the **latest position** of on-duty staff on the live map (`GET /locations/current`). It has no age limit: a worker who is on duty but whose phone has gone quiet is shown at their last ping, and the map shows how old that ping is from its `recordedAt`. A worker with an open session and no ping yet is not listed.
  - **Admins only** can read the **full ping history** of one worker (`GET /locations/history`, [api-contract](api-contract.md)): a required `userId` and a required time range of at most 31 days, newest first, 20 per page (max 100). Planners and Field staff get 403; an unknown user gets 404.
  - **Access note:** every Admin read of a history page writes one log line with the admin's id and the worker's id (never the coordinates), so who looked at whose movements can be reviewed.
  - **Field staff** see only their own duty status and cannot read any position, including their own. Staff cannot see each other.
- **How long we keep it:** raw pings are deleted after **30 days** (`PING_RETENTION_DAYS`) by a scheduled background job (`delete_old_pings`). It runs once at API start and then every 24 hours (`PING_RETENTION_INTERVAL_HOURS`), deleting in batches of 1000 rows (`PING_RETENTION_BATCH_SIZE`) so no delete holds locks for long. Older history therefore does not exist, for Admins either. Duty sessions (start/end only) are kept for payroll-style reporting.
- **What stops weekend/off-duty tracking (three layers):**
  1. **Client:** the browser only watches location while the duty toggle is ON; going off duty stops `watchPosition`.
  2. **Server:** `POST /locations` returns `403 NOT_ON_DUTY` if the user has no open duty session — a buggy or malicious client cannot store pings.
  3. **Auto-close:** the background job `close_stale_duty_sessions` (every 5 minutes) closes an open duty session **12 hours** (`DUTY_AUTOCLOSE_HOURS`) after it started, or at the next **midnight in the business time zone (Asia/Karachi)** after it started, whichever comes first. A session started at 23:50 therefore ends at 00:00. This means **a night shift ends at midnight**: the worker must start duty again to be tracked after it. `ended_at` is set to that deadline, not to the time the job ran, and the session is never deleted. After it closes, the server refuses pings (layer 2), so forgetting to go off duty does not mean tracking all weekend.
- The duty banner distinguishes active sharing from unavailable or blocked positioning so that a worker can see when an on-duty session has no GPS updates.

### 9.2 Offline

- The production service worker prefetches the app shell on the first successful visit. On a fresh offline launch the phone shows a reconnect screen. It must verify the session online before showing private jobs. API responses stay outside the service worker cache.
- A worker who already has an open schedule can queue a start, failure or signed report. Duty changes require a connection because the server controls the tracking session. One pending change per job prevents contradictory submissions. A report and its follow-up completion share a single pending row to preserve their order.
- Status changes and reports that fail with a network error are put in an **IndexedDB outbox** and shown on screen F5 and as a banner ("1 pending").
- The signed-in field view checks its worker-specific queue on entry, retries on reconnect and checks every 30 seconds. Repeated failures increase the delay up to 16 minutes. Try sending now skips that delay. Closing the browser suspends retries until the field view reopens.
- Every queued request carries a **`clientRequestId` (UUID)**; the server stores it and ignores duplicates, so a retry never creates a second report. A repeated start/complete/fail returns the first answer instead of an error.
- Photos are stored compressed (max 1600 px) in IndexedDB until sent.
- If a queued action is rejected (e.g. 409 because the planner reassigned the job meanwhile), it is moved to "needs attention" with the server's message — never silently dropped.

### 9.3 Two planners, one job

- Every job has a `version` integer. The edit form loads it; every update/assign sends it back (`If-Match`-style field `version`).
- SQL: `UPDATE jobs SET …, version = version + 1 WHERE id = :id AND version = :version`. If 0 rows are affected, the API returns **409 `CONCURRENT_MODIFICATION`** with the job's current state (`status`, `assignedTo`, `version` and the last change: who, when, note).
- The planned conflict view shows: *"Hira's assignment changed this job 2 minutes ago. Reload to see the latest version."* with a **Reload** button. **First write wins; the second planner decides deliberately.**

## 10. What we would build next, with another month

1. Real-time map and schedule via SignalR instead of polling.
2. Route ordering suggestions (nearest-next) for the day.
3. Push notifications for new or changed assignments.
4. Photo storage in S3-compatible object storage with signed URLs.
5. Reporting: hours on duty, jobs per staff, failure reasons.
6. Customer-facing job completion email with the signed report as PDF.
7. Full end-to-end test suite and load testing.

## 11. Related documents

- [PRD](PRD.md) · [Technical design](technical-design.md) · [API contract](api-contract.md) · [ADRs](adr/) · [Architecture diagram](diagrams/)
