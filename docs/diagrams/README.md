# Diagrams

| File | What | Owner |
|---|---|---|
| `architecture.drawio` → `architecture.png` ✅ | Deployment + layering picture (required for submission) — update it if the build changes | M1 |
| `erd.png` | Entity relationship diagram (source: Mermaid in specification §5.1) | M2 |
| `job-state.png` | Job state diagram (source: Mermaid in specification §6) | M2 |
| `wireframes/*.png` ✅ | Main screens exported from the mockup canvas (table below) | M3, M4 |

## Screen pictures (`wireframes/`)

Before you build a screen, open its picture and build it to match. Screen numbers (S1, F1…) are from [specification.md §7.1](../specification.md). Colours, type and components: [ui-design-system.md](../ui-design-system.md). Logos and icons: [../brand/](../brand/README.md).

| Picture | Screen |
|---|---|
| `01-login-desktop.png`, `02-login-phone.png` | S1 Login |
| `03-planner-dashboard.png`, `04-planner-dashboard-phone.png` | S2 Dashboard |
| `05-schedule-day.png` | S3 Schedule, day view |
| `06-schedule-week.png` | S4 Schedule, week view |
| `07-job-list.png` | S5 Job list |
| `08-job-form-conflict.png` | S6 Job form, with the two-planner conflict |
| `09-job-detail.png` | S7 Job detail, with status history |
| `10-site-form-map-pin.png` | S10 Site form with map pin |
| `11-live-map.png` | S8 Live map |
| `12-field-my-day.png` | F1 My day |
| `13-field-job-detail.png` | F2 Job detail (field) |
| `14-field-mark-failed.png` | F3 Fail job |
| `15-field-job-report.png` | F4 Job report |
| `16-field-pending-uploads.png` | F5 Pending uploads |
| `17-shared-ui-kit.png` | Shared UI kit (buttons, chips, fields) |

S9 Customers and S11 Users have no picture: build them from the job list (07) and the site form (10). The pictures show an "FF" square where the logo goes; the real app uses the files in `docs/brand/`.

Source canvas: https://claude.ai/artifact/FD77kPLPSfxMMYTqMkpR6c

Edit `.drawio` files in VS Code with the Draw.io Integration extension or at app.diagrams.net. Always commit the exported PNG next to the source.
