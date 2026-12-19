# Diagrams

| File | What | Owner |
|---|---|---|
| `architecture.drawio` → `architecture.png` ✅ | Deployment + layering picture (required for submission) — update it if the build changes | M1 |
| `erd.svg` → `erd.png` ✅ | Entity relationship diagram of the **implemented** database (all tables, columns, keys, indexes). Source of truth: `backend/migrations/versions/` | M2, M5 |
| `job-state.svg` → `job-state.png` ✅ | Job state diagram with who may do each action and the extra checks. Source of truth: `backend/app/services/job_state_machine.py` and `job_service.py` | M2, M5 |
| `wireframes/*.png` ✅ | Main screens exported from the mockup canvas (table below) | M3, M4 |

![ERD](erd.png)

![Job state diagram](job-state.png)

## Keeping the ERD and state diagram current

The ERD and state diagram describe the code, not the other way round. When a migration adds or changes a table, column, key or index, or the state machine changes, edit the `.svg` and export the `.png` again in the same pull request. [specification.md §5 and §6](../specification.md) hold the older Mermaid versions; if they differ from the pictures, the pictures (which follow the code) win.

The `.svg` files are hand-written and open in any browser, VS Code or Inkscape. Export the PNG at 1.25x with headless Chrome (run from the repository root, width and height are the `width` and `height` of the `<svg>` tag):

```powershell
chrome --headless --hide-scrollbars --force-device-scale-factor=1.25 --window-size=2680,1200 --screenshot=docs/diagrams/erd.png "file:///$PWD/docs/diagrams/erd.svg"
```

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
