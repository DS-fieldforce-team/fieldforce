# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com), versions: [SemVer](https://semver.org).

## [Unreleased]

## [1.0.0] - 2026-12-22
First complete release: scheduling, field work, live tracking and deployment.

### Added
- **Authentication and users:** cookie login with strict JWT checks, CSRF double-submit token, token revocation, rate-limited login, role guards, admin user management, and self-service password change.
- **Customers, sites and jobs:** CRUD APIs and screens, a job state machine (Created, Assigned, Started, Completed, Failed) with 409 conflict handling, job history and a status timeline.
- **Planner schedule:** day view (staff by hours, with an unassigned lane) and week view (staff by days).
- **Field staff app (My day):** duty toggle, location pings, start, complete and fail actions with reasons, photo and signature reports, and offline queueing in IndexedDB.
- **Live map and dashboard:** current staff positions, summary counters and an attention list; admin-only ping history.
- **Operations:** structured request logging with a correlation id, nginx security headers (CSP, HSTS, nosniff, frame deny), production Compose overrides with a Tailscale sidecar, a deploy workflow and a Playwright end-to-end test.
- **Demo data:** seeded customers, sites and jobs.

### Changed
- Phone card layouts, FieldForce logo in the top bar, favicon and app icons, automatic app updates, and a polished schedule page with shared button styles.

### Fixed
- Layouts on phones and in dialogs, entry files no longer cached by the browser, and the live map stays below the mobile drawer.
