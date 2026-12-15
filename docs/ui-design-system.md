# UI / UX Design System — FieldForce

> The rulebook for every screen. Three people build UI (M3 planner, M4 field, M5 map/dashboard); this file is what makes it look like **one app**. The brief marks "one set of colours, one button style, one way of showing status" — this is how we meet it.
> Owner: M3 (shared UI kit). Mockups: [FieldForce UI mockups canvas](https://claude.ai/artifact/FD77kPLPSfxMMYTqMkpR6c) — every screen there uses exactly these tokens.
> Screen pictures: [docs/diagrams/wireframes/](diagrams/README.md). Logos and icons: [docs/brand/](brand/README.md).

---

## 1. Principles

1. **Status first.** The first thing anyone looks for is "what state is this job in?" Status is always shown the same way (§5.2) and never by colour alone.
2. **Planner = dense, field = big.** The office screen shows a lot at once on a laptop; the phone screen shows one thing at a time with huge buttons.
3. **Never a dead end.** Every screen has a loading, empty and error state, and every error says what to do next.
4. **Thumb-first on the phone.** The main action lives at the bottom of the screen, within thumb reach.
5. **Quiet UI, loud data.** Neutral backgrounds; colour is reserved for status, priority and the one primary action.

## 2. Colour

### 2.1 Brand and neutrals
| Token | Hex | Use |
|---|---|---|
| `--ff-primary` | `#0F766E` | Primary buttons, active nav, links, focus ring |
| `--ff-primary-hover` | `#115E59` | Hover/pressed primary |
| `--ff-primary-soft` | `#CCFBF1` | Selected rows, active nav background |
| `--ff-bg` | `#F8FAFC` | App background |
| `--ff-surface` | `#FFFFFF` | Cards, dialogs, tables |
| `--ff-border` | `#E2E8F0` | Dividers, input borders |
| `--ff-text` | `#0F172A` | Main text (contrast 17:1 on white) |
| `--ff-text-muted` | `#475569` | Secondary text (7.5:1) |
| `--ff-danger` | `#B91C1C` | Destructive buttons, errors |
| `--ff-warning` | `#B45309` | Warnings, offline banner text |
| `--ff-success` | `#15803D` | Success snackbar icon |

### 2.2 Job status (the one way to show status)
| Status | Text / icon | Background | Icon |
|---|---|---|---|
| Created | `#475569` | `#F1F5F9` | `radio_button_unchecked` |
| Assigned | `#1D4ED8` | `#DBEAFE` | `person` |
| Started | `#B45309` | `#FEF3C7` | `play_circle` |
| Completed | `#15803D` | `#DCFCE7` | `check_circle` |
| Failed | `#B91C1C` | `#FEE2E2` | `cancel` |

All text/background pairs meet WCAG AA (≥ 4.5:1). Status is always **icon + word + colour**, never colour alone (colour-blind users).

### 2.3 Priority
| Priority | Display |
|---|---|
| Urgent | Red text `URGENT` with `priority_high` icon |
| High | Amber text `HIGH` |
| Normal | Not shown (default — reduces noise) |
| Low | Muted text `LOW` |

## 3. Typography

- Font: **Inter** (self-hosted via `@fontsource/inter`, no Google Fonts call — keeps CSP `font-src 'self'`). Fallback `system-ui, sans-serif`.
- Numbers in tables and times: `font-variant-numeric: tabular-nums`.

| Token | Desktop | Phone | Weight | Use |
|---|---|---|---|---|
| `display` | 32 px | 28 px | 700 | Dashboard counters |
| `h1` | 24 px | 22 px | 600 | Page title |
| `h2` | 18 px | 18 px | 600 | Card / section title |
| `body` | 14 px | **16 px** | 400 | Default text (16 px on phone is a hard minimum) |
| `label` | 13 px | 14 px | 500 | Form labels, chips, table headers |
| `caption` | 12 px | 13 px | 400 | Timestamps, hints |

## 4. Layout and spacing

- Spacing scale (4 px base): `4, 8, 12, 16, 24, 32, 48`. Use only these.
- Radius: `8 px` cards/inputs/buttons, `999 px` chips, `16 px` bottom sheets.
- Elevation: cards use a 1 px border, not shadows; dialogs and menus use Material's default shadow.
- **Breakpoints:** phone `< 600 px`, tablet `600–1023 px`, desktop `≥ 1024 px`.
- **Planner shell:** left sidebar 240 px (collapses to icons < 1024 px) + top bar 56 px + content max width 1440 px, 24 px padding.
- **Field shell:** top bar 56 px, content full width with 16 px padding, **sticky bottom action bar** 72 px. No sidebar.

## 5. Components (build once in `shared/`, never re-create)

### 5.1 Buttons
| Variant | Look | Use |
|---|---|---|
| Primary | Filled `--ff-primary`, white text | **One per screen**: the main action |
| Secondary | Outlined, primary text | Other actions |
| Text | No border | Cancel, low-emphasis |
| Danger | Filled `--ff-danger` | Only inside confirm dialogs |

Height: 40 px desktop, **48 px phone** (field primary actions 56 px full-width). Disabled = 40 % opacity + `cursor: not-allowed`. Loading = spinner inside the button + disabled, label stays.

### 5.2 `<app-status-chip [status]>`
Pill, 24 px tall (28 px on phone), icon + label, colours from §2.2. The only allowed way to show job status.

### 5.3 `<app-async-state>`
Wraps every data area. Inputs: `loading`, `error`, `empty`.
| State | Shows |
|---|---|
| Loading | Skeleton blocks shaped like the content (not a lone spinner); after 10 s adds "Still loading…" |
| Empty | Icon, one-line explanation, one action ("No jobs today. **Create job**") |
| Error | Icon, plain message, correlation id in small text, **Retry** button |

### 5.4 Forms
- Material outlined fields, label always visible above, hint text below.
- Validate on blur and on submit; errors in red under the field, starting with what to do ("Enter an end time after the start time").
- Server 400 errors mapped to fields by name; errors not tied to a field shown in a banner at the top of the form.
- Required fields marked with `*`; Save disabled only while submitting (not while invalid — pressing it shows the errors).

### 5.5 Feedback
- **Snackbar** bottom-centre, 4 s: "Job saved", "Assigned to Usman". With **Undo** where possible (unassign).
- **Confirm dialog** for every destructive action. Title = the action as a question ("Delete customer Nishat Mills?"), body = consequence, buttons `Cancel` (text) + action in danger colour with the real verb ("Delete"), never "OK".
- **Conflict (409)** banner on the job form: "Bilal changed this job 2 minutes ago. **Reload**".

### 5.6 Other shared pieces
`<app-page-header>` (title, subtitle, actions) · `<app-priority-badge>` · `<app-user-avatar>` (initials, colour from name hash) · `<app-map>` (Leaflet wrapper) · `<app-offline-banner>` · `<app-confirm-dialog>`.

## 6. Field (phone) rules

- Tap targets ≥ **48 × 48 px**, 8 px apart.
- Primary action in the **sticky bottom bar**, full width, 56 px.
- One column; cards full width; no tables and no hover-only actions.
- Phone numbers are `tel:` links; addresses open maps via a "Directions" button.
- Duty state always visible at the top: green "ON DUTY · sharing location" bar / grey "Off duty".
- Offline: amber banner "Offline · 2 waiting to send" that opens the pending list.
- Inputs use the right keyboard (`type="tel"`, `inputmode="numeric"`).
- Signature pad: full width, 200 px tall, "Clear" button; works in landscape.

## 7. Planner rules

- Schedule day view: rows = staff (avatar + name), columns = hours 07:00–19:00; job blocks sized by time window, coloured by status; **Unassigned** lane pinned at the top with a striped background.
- Dashboard counters are clickable and open the job list pre-filtered.
- Tables: sortable headers, 48 px rows, row click opens detail, actions in a trailing `⋮` menu.
- Map: markers = staff initials in a circle coloured by their current job status; popup with name, job, last seen.

## 8. Writing (microcopy)

- Plain, short, active: "Start job", not "Initiate job execution".
- Buttons say the verb: Save, Assign, Start, Complete, Mark as failed.
- Errors say what happened + what to do: "Couldn't save. Check your connection and try again."
- Times as `09:00–10:00`, dates as `Mon 15 Dec`.
- Never show raw codes or stack traces to users; the correlation id is shown small for support.

## 9. Accessibility checklist

- [ ] Contrast AA for all text (tokens above already pass)
- [ ] Visible focus ring (2 px `--ff-primary`) on every interactive element
- [ ] Every icon-only button has `aria-label`
- [ ] Status never by colour alone
- [ ] Forms usable by keyboard; errors linked with `aria-describedby`
- [ ] Respects `prefers-reduced-motion`

## 10. Implementation (Angular Material)

- Material 3 theme with primary palette generated from `#0F766E`; tokens above exposed as CSS custom properties in `src/styles/_tokens.scss`.
- Density: `-1` on planner screens, `0` on field screens.
- Icons: Material Symbols (self-hosted).
- No hard-coded colours or font sizes in component styles — use tokens. Reviewers reject PRs that do.
