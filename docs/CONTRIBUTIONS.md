# Contribution Statement — FieldForce (DI-322, Project 3)

Group number: **__** · Submitted: 22 Dec 2026 · Release: [v1.0.0](https://github.com/DS-fieldforce-team/fieldforce/releases/tag/v1.0.0)

> Roll numbers are deliberately **not** stored in this public repository; they are in the class registration sheet held by the CR.

Each member built and can explain the parts listed against their name. PR links are the evidence.

| Member | GitHub | Built (owner of) | Key PRs |
|---|---|---|---|
| Maaz Hameed (Lead) | @maazhameed-py | Repo & workflow, FastAPI and Angular scaffolds, database schema & Alembic setup, error handling, job state machine, status actions, optimistic concurrency, CI, Docker Compose, authentication & security (JWT in HttpOnly cookie, CSRF protection, token revocation, auth/CSRF security tests), always-on deployment on a shared EC2 host with full isolation (own Compose project and network, own Tailscale Funnel identity, resource limits, `ff` management script, tested shell guards, deploy workflow over Tailscale), release | #124, #128–#131, #132–#137, #139–#140, #142–#143, #204–#207, #220–#223 |
| Amos Shahzad | @AmosShehzad | Seed data, Swagger, users/customers/sites/jobs APIs, status history, unit & integration tests | #141, #144–#151, #172, #174 |
| Shehzad Shafique | @Shahzad-Shafiq | Shared UI kit, layout, schedule day & week views, jobs/customers/sites/users screens, nginx security headers, end-to-end test | #167–#171, #173, #213–#219 |
| Hussain Raza | @syedHussainRaza321 | Field app screens, report API & file storage, photos & signature, PWA & offline outbox, authorization/input security tests, final specification | #175–#176, #178–#182, #184–#185 |
| Moeed Zahid | @mmoeedz | Duty & location APIs, geolocation, live map, dashboard API & screen, privacy jobs, logging & correlation id, login rate limiting, diagrams, clean-machine README test | #152, #155, #157–#166, #177, #186–#194 |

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
