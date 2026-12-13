# Contribution Statement — FieldForce (DI-322, Project 3)

Group number: **__** · Submitted: 22 Dec 2026

> Roll numbers are deliberately **not** stored in this public repository; they are in the class registration sheet held by the CR.

Each member built and can explain the parts listed against their name. PR links are the evidence.

| Member | GitHub | Built (owner of) | Key PRs |
|---|---|---|---|
| Maaz Hameed (Lead) | @ | Repo & workflow, FastAPI scaffold, CI, Docker Compose, authentication & security (JWT in HttpOnly cookie, CSRF protection, token revocation, auth/CSRF security tests), always-on deployment on a shared EC2 host with full isolation (own Compose project and network, own Tailscale Funnel identity, resource limits, `ff` management script, tested shell guards, deploy workflow over Tailscale), release | #… |
| Amos Shahzad | @ | Database schema, Alembic migrations & seed data, error handling, Swagger, users/customers/sites/jobs APIs, job state machine, status history, optimistic concurrency, unit & integration tests | #… |
| Shehzad Shafique | @ | Angular app & shared UI kit, layout, schedule day & week views, jobs/customers/sites/users screens, nginx security headers, end-to-end test | #… |
| Hussain Raza | @ | Field app screens, report API & file storage, photos & signature, PWA & offline outbox, authorization/input security tests, final specification | #… |
| Moeed Zahid | @ | Duty & location APIs, geolocation, live map, dashboard API & screen, privacy jobs, logging & correlation id, login rate limiting, diagrams, clean-machine README test | #… |

## Shared work
- Specification and PRD: all (sections owned per area)
- Architecture diagram: Maaz; ERD: M2; wireframes: M3, M4
- Tests: each member for their own services

## Sign-off
Each member confirms this table is accurate.

- [ ] Maaz Hameed
- [ ] Amos Shahzad
- [ ] Shehzad Shafique
- [ ] Hussain Raza
- [ ] Moeed Zahid
