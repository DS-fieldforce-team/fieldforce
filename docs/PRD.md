# Product Requirements Document — FieldForce

| | |
|---|---|
| **Product** | FieldForce — field force scheduling and tracking |
| **Course** | DI-322 Web Technologies, Project 3 |
| **Team** | 5 members (see [CONTRIBUTIONS.md](CONTRIBUTIONS.md)) |
| **Project lead** | Maaz Hameed |
| **Status** | Draft v0.1 — 13 Dec 2026 |
| **Internal target** | Sat 20 Dec 2026 (hard deadline Tue 22 Dec 2026, 11:59 pm) |

---

## 1. Problem

A company sends staff out to customer sites. Today, planning who goes where is done on paper or in chat groups: the office cannot see where people are, jobs get double-booked or forgotten, and proof of work (notes, photos, customer sign-off) arrives late or not at all.

## 2. Goal

One system where:

- **planners** create jobs and assign them to staff for a date and time window,
- **field staff** see their day on their phone, do the job and record proof of it,
- **the office** sees live where everyone is and whether the day is going to plan.

The business rules are deliberately simple. Marks — and value — come from a **finished, polished product across the whole stack**.

## 3. Personas

| Persona | Device | Needs | Pain today |
|---|---|---|---|
| **Admin** (Ayesha) | Laptop | Manage who can log in and with which role | Ex-staff still have access |
| **Planner** (Bilal) | Laptop, two monitors | See the whole week, spot unassigned jobs, re-plan fast, see where staff are | No overview; calls staff to ask where they are |
| **Field staff** (Usman) | Mid-range Android phone, one hand, weak signal | Know today's jobs in order, get to the site, finish and record the job quickly | Paper forms, lost photos, no signature proof |

## 4. User stories

Priority: **P0** = required by the brief, **P1** = "beyond the brief", **P2** = only if time is left.

### Authentication and users
| ID | Story | Pri |
|---|---|---|
| US-01 | As any user, I log in and land on the page for my role. | P0 |
| US-02 | As an admin, I create, edit and deactivate users and set their role. | P0 |
| US-03 | As a deactivated user, I cannot log in, and my existing token stops working. | P0 |
| US-04 | As any user, when I log out my session ends on the server, not just in the browser. | P1 |

### Customers and sites
| ID | Story | Pri |
|---|---|---|
| US-10 | As a planner, I manage customers (name, contact person, phone, email). | P0 |
| US-11 | As a planner, I manage sites for a customer, with an address and a pin on a map. | P0 |

### Jobs and scheduling
| ID | Story | Pri |
|---|---|---|
| US-20 | As a planner, I create a job (title, description, site, date, time window, priority). | P0 |
| US-21 | As a planner, I assign or re-assign a job to a staff member. | P0 |
| US-22 | As a planner, I see a **day view** and a **week view** of who does what, with unassigned jobs clearly visible. | P0 |
| US-23 | As a planner, I get a clear message if another planner changed the job while I was editing it. | P1 |
| US-24 | As a planner, I see the full status history of a job. | P0 |

### Field work
| ID | Story | Pri |
|---|---|---|
| US-30 | As field staff, I see today's jobs in the order I should do them. | P0 |
| US-31 | As field staff, I open a job and see the site, the contact, directions and what to do. | P0 |
| US-32 | As field staff, I start a job, complete it, or mark it failed with a reason. | P0 |
| US-33 | As field staff, I record a report: notes, at least one photo, and a customer signature on screen. | P0 |
| US-34 | As field staff, if I lose signal my report is kept and sent automatically later. | P1 |
| US-35 | As field staff, I go on duty and off duty; my location is only shared while on duty. | P0 |

### Monitoring
| ID | Story | Pri |
|---|---|---|
| US-40 | As a planner, I see a live map of on-duty staff and the job each is on. | P0 |
| US-41 | As a planner, I see a dashboard: completed today, in progress, overdue, unassigned. | P0 |

## 5. Functional requirements (summary)

- **FR-1** Token-based authentication; roles `Admin`, `Planner`, `FieldStaff` enforced **on the server for every request**.
- **FR-2** CRUD for users, customers, sites, jobs.
- **FR-3** Job status flow `Created → Assigned → Started → Completed | Failed(reason)`, enforced by the API. Every change written to `JobStatusHistory`, never overwritten.
- **FR-4** Job queries: by staff + date (field app); by date range + status (planner).
- **FR-5** Report submission with ≥1 photo upload and a signature image.
- **FR-6** Location pings in (on duty only); current-positions endpoint out.
- **FR-7** Dashboard figures computed **on the server**.
- **FR-8** All data access through **hand-written SQL over MySQL** (no ORM — teacher-approved replacement for Dapper, see ADR-0008); API documented in **Swagger** served by the app.

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| **Mobile UX** | Field side usable one-handed on a 360 px wide phone; tap targets ≥ 44 px; body text ≥ 16 px |
| **UI states** | Every data screen handles **loading, empty, failed** |
| **Feedback** | Every destructive action asks for confirmation; every save shows success |
| **Forms** | Client-side validation; server validation errors shown against the right field |
| **Consistency** | One colour palette, one button style, one status-chip style (Angular Material) |
| **Security** | Hashed passwords (BCrypt); JWT in HttpOnly cookie with CSRF protection; immediate revocation on logout/role change/deactivation; explicit token validation; security headers (CSP); no secrets in Git; role checks server-side |
| **Reliability** | No unhandled exception reaches the user as a stack trace; consistent error shape |
| **Performance** | Main screens load in < 2 s on local network with seed data |
| **Privacy** | Location recorded only on duty; pings auto-deleted after retention period |
| **Run anywhere** | `docker compose up` on a clean machine creates DB, seeds data, starts everything |

## 7. Success criteria (Definition of "done" for the product)

1. The demo script ([demo-script.md](demo-script.md)) runs end to end on a phone through a public HTTPS URL without errors.
2. A stranger can clone the repo and run it from the README alone.
3. Every member can explain, in the viva, the area they own.
4. All P0 stories are done; at least three P1 items are done.

## 8. Out of scope

Skills matching, route optimisation, billing/invoicing, multi-company tenancy, push notifications, native mobile apps, multi-day jobs, more than one staff member per job, customer portal.

## 9. Assumptions

- One company, one time zone (Asia/Karachi), stored in UTC.
- Staff have a smartphone with a modern browser, GPS and camera.
- Map tiles from OpenStreetMap are acceptable for a demo.
- Photos are stored on the server's disk (Docker volume), not a cloud bucket.

## 10. Milestones

| Milestone | Date | Outcome |
|---|---|---|
| **M0 Foundations** | Sun 14 Dec | Docs agreed, repo + board ready, walking skeleton (login → API → MySQL) running in Docker |
| **M1 Core** | Wed 17 Dec | All P0 flows work end to end |
| **M2 Beyond the brief & polish** | Fri 19 Dec | P1 items, UX states, tests, Tailscale Funnel demo tested on a phone |
| **M3 Release** | Sat 20 Dec | Docs final, README verified on a clean machine, `v1.0.0` tagged, demo rehearsed |
| Buffer | 21–22 Dec | Bug fixes only |
