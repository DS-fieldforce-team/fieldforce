# API Contract — FieldForce v1

> Agreed on day 1 so frontend and backend can build in parallel. **Swagger (`/swagger`) is the source of truth once code exists**; change this file in the same PR as any contract change, and tell the frontend owner.

- Base path: `/api`
- Auth: the browser sends the **`ff_access` HttpOnly cookie** set at login. State-changing requests (POST/PUT/PATCH/DELETE) must also send **`X-XSRF-TOKEN`** (Angular does it automatically from the `XSRF-TOKEN` cookie). Swagger/tests may instead send `Authorization: Bearer <jwt>` (no CSRF header needed). Public: `POST /auth/login`, `/health`.
- JSON: camelCase; dates `YYYY-MM-DD`; times `HH:mm`; timestamps ISO-8601 UTC (`2026-12-15T04:30:00Z`)
- Errors: ProblemDetails (see technical-design §7)
- Correlation id: every response has an `X-Correlation-Id` header and every error body a `correlationId`. A request may send its own `X-Correlation-Id` (8–64 characters of letters, digits, `_` or `-`); anything else is replaced. Quote it when reporting a problem.
- Lists: `?page=1&pageSize=20` → `{ items: [], page, pageSize, totalCount }`
- Concurrency: job updates carry `version`; mismatch → `409 CONCURRENT_MODIFICATION`
- Interactive API documentation is served at `/swagger` (also proxied by nginx); its error responses use `application/problem+json`.

Example error response:
```json
{
  "type": "https://fieldforce/errors/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "detail": "Check the fields.",
  "errors": { "title": ["This field cannot be blank."] }
}
```

Roles: **A** = Admin, **P** = Planner, **F** = FieldStaff

## Auth
| Method | Path | Roles | Body → Response |
|---|---|---|---|
| POST | `/auth/login` | public | `{ email, password }` → `200 { user: { id, fullName, role }, expiresAt }` + `Set-Cookie: ff_access` (HttpOnly) + `Set-Cookie: XSRF-TOKEN`. Any failure → `401 INVALID_CREDENTIALS`; more than 5 attempts a minute from one client address → `429 RATE_LIMITED` with `Retry-After` (the development-only `/auth/token` shares the same count) |
| POST | `/auth/logout` | A P F | → `204`; clears cookies and bumps `token_version` (all sessions end) |
| POST | `/auth/change-password` | A P F | `{ currentPassword, newPassword }` → `200` same body as login, with a fresh cookie. Wrong current password → `400` on `currentPassword` (never 401). Ends every older session, clears `mustChangePassword`. 5/minute per IP |
| GET | `/auth/me` | A P F | → `{ id, fullName, email, role, mustChangePassword }`; called on app start. Also refreshes the `XSRF-TOKEN` cookie. `mustChangePassword` is true after an admin created the user or reset the password |
| POST | `/auth/token` | public | dev/testing only (not registered when `APP_ENV=production`): form fields `username` (the email) and `password` → `{ access_token, token_type: "bearer" }`, no cookie. The names are the OAuth2 ones, so Swagger's Authorize button can use it |

## Users
| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/users?role=&isActive=&search=&page=&pageSize=` | A | `{ items, page, pageSize, totalCount }`; ordered by name then id |
| GET | `/users/{id}` | A | |
| POST | `/users` | A | `{ fullName, email, password, role }` → 201; duplicate email → 400 with an `email` field error |
| PUT | `/users/{id}` | A | `{ fullName, email, role, isActive }` — role change or deactivation bumps `token_version` in the same update |
| POST | `/users/{id}/reset-password` | A | `{ newPassword }` → 204; 5/minute per IP; bumps `token_version` in the same update |

## Customers
| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/customers?search=&page=&pageSize=` | A P | `{ items, page, pageSize, totalCount }`; ordered by name then id |
| GET | `/customers/{id}` | A P | includes `sites[]` |
| POST | `/customers` | A P | `{ name, contactName, phone, email }` → 201 |
| PUT | `/customers/{id}` | A P | `{ name, contactName, phone, email }` |
| DELETE | `/customers/{id}` | A P | → 204; deletes unused sites; 409 `IN_USE` if a site has jobs |

## Sites
| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/sites?customerId=&search=&page=&pageSize=` | A P | `{ items, page, pageSize, totalCount }`; ordered by name then id |
| GET | `/sites/{id}` | A P F(only if one of their jobs) | `{ id, customerId, name, address, latitude, longitude }` |
| POST | `/sites` | A P | `{ customerId, name, address, latitude, longitude }` → 201; latitude −90..90, longitude −180..180 |
| PUT | `/sites/{id}` | A P | same fields as create |
| DELETE | `/sites/{id}` | A P | → 204; 409 `IN_USE` if it has jobs |

## Jobs
`JobDto`:
```json
{
  "id": 42, "title": "Pump check", "description": "…",
  "site": { "id": 3, "name": "Nishat Mills", "address": "…", "latitude": 31.47, "longitude": 74.41,
            "customer": { "id": 1, "name": "Nishat", "contactName": "Ahmed", "phone": "+92…" } },
  "jobDate": "2026-12-15", "windowStart": "09:00", "windowEnd": "10:00",
  "priority": "High", "assignedTo": { "id": 7, "fullName": "Usman" },
  "status": "Assigned", "failureReason": null, "isOverdue": false, "version": 3
}
```

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/jobs?from=&to=&status=&assignedTo=&unassigned=true&overdue=true&page=&pageSize=` | A P | inclusive date filters; `status`, `assignedTo`, or `unassigned=true`; `assignedTo` and `unassigned=true` cannot be combined. `overdue=true` keeps only jobs that are not Completed or Failed and whose window end has passed (Asia/Karachi), the same rule as the dashboard's Overdue counter and `isOverdue`. Paginated `{ items: JobDto[], page, pageSize, totalCount }`, default 20, max 100 |
| GET | `/jobs/schedule?from=&to=` | A P | required inclusive date range; `{ unassigned: JobDto[], staff: [{ user, jobs: JobDto[] }] }`; includes active FieldStaff with no jobs |
| GET | `/jobs/mine?date=YYYY-MM-DD` | F | required date; caller's jobs only as `JobDto[]`, ordered by windowStart, priority, then id |
| GET | `/jobs/{id}` | A P, F(own) | `JobDto`; FieldStaff receives 403 for another worker's job |
| POST | `/jobs` | A P | `{ title, description, siteId, jobDate, windowStart, windowEnd, priority, assignedTo? }` → 201 (status Created or Assigned); `windowEnd` must be later than `windowStart` |
| PUT | `/jobs/{id}` | A P | same fields + `version`; only while Created/Assigned; stale version → 409 `CONCURRENT_MODIFICATION` with current state |
| DELETE | `/jobs/{id}` | A P | → 204; only while Created |
| GET | `/jobs/{id}/history` | A P, F(own) | oldest-first `[{ oldStatus, newStatus, changedBy, changedAt, note }]`; initial `oldStatus` is `null`; `changedBy` is the actor's full name |

### Status actions (each validated by the state machine)
| Method | Path | Roles | Body |
|---|---|---|---|
| POST | `/jobs/{id}/assign` | A P | `{ staffId, version }` |
| POST | `/jobs/{id}/unassign` | A P | `{ version }` |
| POST | `/jobs/{id}/start` | F(own) | `{ clientRequestId? }` |
| POST | `/jobs/{id}/complete` | F(own) | `{ clientRequestId? }` — requires report |
| POST | `/jobs/{id}/fail` | F(own) | `{ reason, clientRequestId? }` |

Every status action returns `{ id, status, failureReason }`. Errors: `403 FORBIDDEN` (not your job), `403 NOT_ON_DUTY` (start), `404 NOT_FOUND`, `409 INVALID_TRANSITION`, `409 JOB_NOT_TODAY` (start; the job is for another day), `400 VALIDATION_FAILED` (complete without a report; fail with a reason shorter than 5 characters; assign to someone who is not an active FieldStaff), `409 CONCURRENT_MODIFICATION` (assign/unassign with an old `version`, or the job changed at the same moment; the body has `current: { id, status, version, assignedTo: { id, fullName } | null, lastChange: { changedBy, changedAt, note } | null }`). Assigning a job that is already Assigned is a reassign. Reload the job after any action to get its new `version`.

**Retries (`clientRequestId`).** `start`, `complete` and `fail` accept an optional `clientRequestId` (a UUID; anything else is `400 VALIDATION_FAILED`). Send a new one for each action and send the same one again when you retry it. A repeat of an action that already worked returns `200` with the first answer and changes nothing, so a lost reply never shows as an error. The same id on a different request (another job, another action, another worker, or another `reason`) is `422 IDEMPOTENCY_KEY_REUSED` and changes nothing. Without an id a repeat is a normal `409 INVALID_TRANSITION`.

## Reports

For a Started job send `notes` (1–10000 characters), repeated `photos[]`, a PNG `signature` (also ≤5 MB) and a UUID `clientRequestId`. The upload returns the same body as GET. A new submission on an existing report or inactive job returns 409. Reusing a key across jobs returns 422. Treat file URLs as opaque, including `signature-{id}`. Another worker’s report or file returns 404. Images are re-encoded and limited to 25 megapixels.
| Method | Path | Roles | Notes |
|---|---|---|---|
| POST | `/jobs/{id}/report` | F(own) | `multipart/form-data`: `notes`, `photos[]` (1–5, ≤5 MB, jpeg/png), `signature` (png), `clientRequestId` → 201; duplicate `clientRequestId` → 200 with the existing report |
| GET | `/jobs/{id}/report` | A P, F(own) | `{ notes, photos: [{ id, url }], signatureUrl, submittedAt }` |
| GET | `/files/{id}` | A P, F(own) | streams the image; works directly in `<img src>` because the auth cookie is sent automatically |

## Duty and location
| Method | Path | Roles | Notes |
|---|---|---|---|
| POST | `/duty/start` | F | opens a session (idempotent: if one is open it is kept) → `{ onDuty, startedAt }` |
| POST | `/duty/end` | F | closes it (harmless if none is open) → `{ onDuty: false, startedAt: null }` |
| GET | `/duty/me` | F | `{ onDuty, startedAt }` |
| POST | `/locations` | F | `{ latitude, longitude, accuracy?, recordedAt }` → 202 `{ accepted: true }`; 403 `NOT_ON_DUTY` and nothing is stored when no duty session is open. Latitude -90 to 90, longitude -180 to 180, accuracy ≥ 0 (metres), `recordedAt` an ISO 8601 time **with** a zone (stored as UTC); unknown or invalid fields → 400 |
| GET | `/locations/current` | A P | `[{ user: { id, fullName }, latitude, longitude, recordedAt, currentJob?: { id, title } }]` — the latest ping of each active worker with an open duty session, ordered by name; `recordedAt` is UTC (ends in `Z`); `currentJob` is the worker's job in `Started` status and is left out when there is none |
| GET | `/locations/history?userId=&from=&to=&page=&pageSize=` | A | One worker's stored pings, newest first: `{ items: [{ latitude, longitude, accuracy, recordedAt }], page, pageSize, totalCount }`. `userId`, `from` and `to` are required; `from` and `to` are ISO 8601 times **with** a zone (use `Z`; in a URL write `+` as `%2B`), both ends inclusive, `to` not before `from` and at most 31 days after it, else 400 `VALIDATION_FAILED`. Unknown `userId` → 404; Planner and FieldStaff → 403. Ordered by `recordedAt` then id, both descending; default `pageSize` 20, max 100. `accuracy` is metres or `null`; `recordedAt` is UTC (ends in `Z`). Only pings still inside the retention period exist. Every read is logged (admin id and user id, never the coordinates) |

## Dashboard
| Method | Path | Roles | Response |
|---|---|---|---|
| GET | `/dashboard/summary?date=` | A P | `{ completedToday, inProgress, overdue, unassigned }` |
| GET | `/dashboard/attention?date=&limit=` | A P | `{ items: [{ id, title, siteName, jobDate, windowStart, windowEnd, status, priority, assignedTo, reason }], totalCount }` |

- `date` (`YYYY-MM-DD`) is optional and defaults to today in Asia/Karachi; an invalid date is `400`. For today, "overdue" means the window end has passed now; for any other date, it had passed by the end of that date. Definitions: [specification §8](specification.md).
- The four counters come from one SQL aggregate query. "Completed today" counts jobs whose history row for `Completed` falls inside that Karachi day.
- `attention` lists overdue jobs first, then unassigned ones (a job that is both shows once, as `overdue`), ordered by `jobDate`, `windowStart`, priority, `id`. `reason` is `overdue` or `unassigned`; `assignedTo` is `{ id, fullName }` or `null`.
- `limit` is 1–100 (default 20); `totalCount` is how many jobs need attention in all, so the screen can say "20 of 57". There is no paging: counters link to the filtered job list for the rest.

## Health
| GET | `/health` · `/health/ready` | public | 200 / 503 |
|---|---|---|---|
