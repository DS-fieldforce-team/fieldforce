# fieldforce — brand guide

<p><img src="logo.svg" alt="fieldforce" height="72"></p>

## Idea
The **dot of the "i" is a location pin**. The name and the place become one mark: *work that happens in the field, at a known location*. The pin on its own is the app icon, so the symbol and the name always belong together.

- **Pin with an open centre**: the job's site; the hole is real empty space, so the mark works on any background.
- **Two-tone wordmark**: *field* (where) in slate, *force* (the team) in teal.
- Lowercase, tightly spaced Inter Bold: modern, calm, readable on a phone.

## Colours
| Use | Light background | Dark / teal background | Token |
|---|---|---|---|
| "field" | `#0F172A` slate | `#FFFFFF` | `--ff-text` |
| "force" + pin | `#0F766E` teal | `#5EEAD4` light teal | `--ff-primary` |
| App icon | `#14B8A6` pin on `#0F172A` tile | — | — |

## Files
| File | Use |
|---|---|
| `logo.svg` | **Primary logo** on white or light grey |
| `logo-dark.svg` | On teal, slate or photos (white + light teal) |
| `logo-mono-black.svg` / `logo-mono-white.svg` | One colour: print, stamps, watermarks |
| `mark.svg` | Pin alone, teal: app top bar, sidebar, avatars |
| `mark-white.svg` / `mark-black.svg` | Pin alone on dark / for one-colour use |
| `app-icon.svg` | Rounded app tile: README, slides, store-style previews |
| `app-icon-maskable.svg` | Full-bleed PWA icon source (pin inside the safe zone) |
| `favicon.svg` | Browser tab icon (tuned for 16–32 px) |
| `png/` | Ready PNGs: logos at 64/128/256 px high, marks and app icon up to 1024 px |
| `angular-public/` | **Copy into `frontend/public/`**: `favicon.ico` (16–64), `favicon.svg`, `apple-touch-icon.png`, `icons/icon-72…512` (names `@angular/pwa` expects) |

The wordmark is **converted to outlines** (from Inter Bold, with real kerning), so it looks the same everywhere, even where Inter isn't installed.

## Rules
- **Clear space:** keep at least the height of the pin empty around the logo.
- **Minimum size:** full logo 96 px wide (24 px high); pin alone 16 px.
- **Don't:** recolour outside this palette, stretch, rotate, outline, add shadows or gradients, move the pin, or retype the name in another font.
- On busy backgrounds, place `logo-dark.svg` on a solid slate or teal panel.

## In the Angular app (M3)
```html
<!-- src/index.html -->
<link rel="icon" href="favicon.ico" sizes="any">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="theme-color" content="#0F766E">
```
`manifest.webmanifest`: `"name": "fieldforce"`, `"theme_color": "#0F766E"`, `"background_color": "#0F172A"`, icons with `"purpose": "maskable any"`.
- Sidebar header and phone top bar: `mark.svg` (24–32 px) + the word "fieldforce", or `logo.svg` at 28 px high.
- Login page: `logo.svg` (light side) or `logo-dark.svg` (teal side panel).
- The HTML mockups use an "FF" square placeholder; the real app uses these files instead.
