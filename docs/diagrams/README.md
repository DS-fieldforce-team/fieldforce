# Diagrams

| File | What | Owner |
|---|---|---|
| `architecture.drawio` → `architecture.png` ✅ | Deployment + layering picture (required for submission) — update it if the build changes | M1 |
| `erd.png` | Entity relationship diagram (source: Mermaid in specification §5.1) | M2 |
| `job-state.png` | Job state diagram (source: Mermaid in specification §6) | M2 |
| `wireframes/*.png` | Main screens exported from the mockup canvas | M3, M4 |

**UI mockups (source of truth for screens):** https://claude.ai/artifact/FD77kPLPSfxMMYTqMkpR6c — Login (desktop + phone) · Planner: dashboard (desktop + phone), schedule day and week views, job list, job form with the two-planner conflict, job detail with status history, site form with map pin, live map · Field: my day, job detail, mark as failed, job report, pending uploads · Shared UI kit. Customers and Users screens follow the job list + site form patterns. Export each artboard as PNG into `wireframes/` for the spec.

Edit `.drawio` files in VS Code with the Draw.io Integration extension or at app.diagrams.net. Always commit the exported PNG next to the source.
