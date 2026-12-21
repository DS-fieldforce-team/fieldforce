# Live Demo Backup — lead laptop with Compose + Funnel

> **Purpose:** if the always-on server link ([deployment runbook](deployment-runbook.md)) fails on demo day, the lead laptop runs the same app and shares it over HTTPS with Tailscale Funnel, so a phone on **mobile data** can use GPS, camera and the signature pad ([ADR-0007](adr/0007-tailscale-funnel-for-demo.md), point 5).
> **Issue:** #121 · **Owner:** M5 · **Laptop owner:** the lead (M1).
> **Status: phone and Funnel tests passed on 2026-12-20; the lead-laptop items are still open.** The laptop side was dry-run on 2026-12-19. The phone test (Android and iPhone) and the Funnel test (iPhone on mobile data, Tailscale app off) were run on 2026-12-20 on the developer's PC (§1), not on the lead's laptop and account. Every box that needs the lead or the lead's laptop is unticked on purpose. Tick a box only when that person has done it, then write the date next to it.

Commands are for Windows PowerShell unless marked bash. Replace `8080` with your `WEB_PORT` (default `80`).

## 1. What was checked on 2026-12-19 and what was not

Dry run on a Windows 11 laptop with Docker Desktop (Engine 29.10.2): fresh `.env`, `docker compose up -d --build` from `main` at commit `36b5ee6`, real HTTP calls through the `web` container.

| Check | Result |
|---|---|
| Stack starts from `docker compose up --build` (db, api, web healthy) | Works. 38 s with cached images; first run about 5 minutes |
| `/api/health/ready`, `/swagger`, login page and SPA routes | 200 |
| Login as planner, as admin, as field worker (Usman) | 200, cookie `HttpOnly; Secure; SameSite=strict; Path=/api` |
| Planner calling a field endpoint, field worker calling `/users` | 403 |
| POST without CSRF header | 400 |
| Customers and sites lists | 200 |
| Login with `Host` and `Origin` of a `*.ts.net` address and `X-Forwarded-Proto: https` (what Funnel sends) | 200; wrong Origin is 400 |
| `deploy/smoke-test.sh` against the local stack with `APP_ENV=production` | All checks pass (it fails only the "dev token route" line when `APP_ENV=development`) |
| `docker-compose.prod.yml` renders (`docker compose config`) and both `serve-*.json` files are valid JSON | Yes |
| Job list, schedule, "my jobs", job detail | Were 500 on `main` at `36b5ee6` (MySQL returns TIME columns as `timedelta`). Fixed by PR #160, which is merged. Re-tested below |
| Starting a job | Was 403 `NOT_ON_DUTY` with no duty endpoint at `36b5ee6`. The duty, location and dashboard endpoints are now merged. Re-tested below |
| My day, Live map and Dashboard screens | Were placeholders at `36b5ee6`. Now merged (PRs #157, #161, #163). Screens not re-checked in a browser |
| GPS, camera, signature, offline queue | Code is now merged (#157, #179, #180, #182). Not tested on a phone at that point. GPS, camera and signature were tested on 2026-12-20 (below); the offline queue was not |
| Tailscale Funnel / serve, HTTPS certificate, a phone on mobile data | Not tested at that point (no Tailscale on the dry-run machine). Tested on 2026-12-20 on the developer's PC (below). Still to do on the lead's laptop and account |

Nothing in `docker-compose.yml`, `deploy/` or `.env.example` turned out to be broken, so none of them was changed. Two things were found that need a decision, see §4 (`APP_ENV`) and §8 (no restart after a reboot).

### Re-test on 2026-12-19, `main` at `09a4df8`

Fresh `docker compose up -d --build`, then HTTP calls through the `web` container as the seeded users (`Demo@12345`). `APP_ENV=development`.

| Check | Result |
|---|---|
| `deploy/smoke-test.sh` | All lines ok except "dev token route is not there", which is expected with `APP_ENV=development` (401 instead of 404) |
| Field worker: `GET /duty/me`, `POST /duty/start` twice | 200, then 200 with the same `startedAt` (start is idempotent) |
| Field worker: `POST /locations` while on duty | 202 `{"accepted":true}` |
| Planner: `GET /locations/current` | 200, the worker's position and current job |
| Field worker: `GET /locations/current` | 403 |
| Planner: `GET /dashboard/summary` and `/dashboard/attention` | 200 |
| Planner: `GET /jobs` | 200 (the TIME column fix works on real MySQL) |
| Field worker: `POST /duty/end`, then `POST /locations` | 200, then 403 `NOT_ON_DUTY` |

At that point still not tested: a phone, Tailscale serve or Funnel, the HTTPS certificate, and the camera, signature and offline queue in a real browser. The phone and Funnel tests were done on 2026-12-20, see below.

### Phone and Funnel tests on 2026-12-20, `main` at `891b323`

Run on the developer's Windows 11 PC (Docker Desktop, WSL 2 engine), not on the lead's laptop. Fresh `.env` with `COOKIE_SECURE=true`. The private link was `tailscale serve --bg 8080`; the public link was `tailscale funnel --bg 8080`, after Funnel was allowed in the Tailscale admin console. Each run: log in as Usman, go on duty and allow location, start the job, add a camera photo, draw a signature, submit and complete.

| Run | Phone and route | Job | Result |
|---|---|---|---|
| 1 | Android, Wi-Fi, private link (tailnet) | #32 | All steps worked. The planner sees the report with the photo and the signature |
| 2 | iPhone, private link (Tailscale app on) | #33 | Same. The first report upload was refused by nginx with 400 and an empty body; the retry was saved (201). Cause not found |
| 3 | iPhone, mobile data, Tailscale app off, through Funnel, `APP_ENV=production` | #34 | Same. Every request reached the server from the phone's public address, not a Tailscale address |

Also found:

| Finding | Detail |
|---|---|
| Duty ends at the next Asia/Karachi midnight | Rule from the specification §9.1 (a night shift ends at midnight). A **Start** just after midnight was refused with 403 `NOT_ON_DUTY`. Go on duty again, or avoid testing around midnight |
| Funnel switched off afterwards | `tailscale funnel reset`, then `tailscale serve --bg 8080`. Checked through Tailscale's public entry points: the public address no longer answers, the private link still does |
| Tested afterwards (Android, job #31) | The offline queue and the Off duty check, both passed (see §5) |
| Battery (step 10) | 56 % to 54 % on an Android phone over one short run (job #32). Not measured over a long session on duty |
| Not tested | All of this on the lead's laptop and account |
| Not recorded | Phone model and browser version. Write them in the §5 result line when known |

### What the demo needs that is not on `main` yet

Nothing from the earlier list is open any more. Left to do: the same checks on the lead's laptop and Tailscale account, and the live-demo run in §6.

## 2. Hardware and software checklist (lead laptop)

| Done | Item | Owner |
|---|---|---|
| ☐ | Laptop with at least 8 GB RAM and 10 GB free disk, charger and a spare charger in the bag | M1 |
| ☐ | Docker Desktop installed, WSL 2 backend, set to **start when you sign in**, automatic updates off during demo week | M1 |
| ☐ | Tailscale installed, signed in, started at login (`tailscale status` shows the laptop online) | M1 |
| ☐ | Tailnet policy lets this laptop use Funnel (`funnel` node attribute for it), and MagicDNS and HTTPS certificates are on (runbook §2) | M1 |
| ☐ | Repo cloned at the demo commit or tag (write it here: ______), `git status` clean | M1 |
| ☐ | `.env` made for this laptop (§3). Not copied from the server. Never committed | M1 |
| ☐ | Images built while online: `docker compose build`, then `docker compose up -d` once, so the demo does not depend on the internet to start | M1 |
| ☐ | Git Bash installed (the smoke test is a bash script) | M1 |
| ☐ | Phone for the test has Chrome or Safari, location services on, battery saver **off**, charged | M5 |
| ☐ | Phone also signed in to the same Tailscale account, for fallback B in §7 | M5 |
| ☐ | A second phone or a teammate's hotspot available for the laptop's internet, for fallback C in §7 | M5 |
| ☐ | Backup laptop prepared the same way (demo script: "Backup laptop running the same") | M1 |
| ☐ | Phone screen recording of a full good run (login, duty, job, photo, signature), saved on two devices, for fallback E in §7 | M4 |

## 3. Start, health-check and reset

**First time on this laptop**
```powershell
cd <path>\fieldforce
copy .env.example .env
```
Edit `.env` as the [README](../README.md#quick-start-any-machine-with-docker) says (database password in two places, `JWT_SECRET`), and also set:

| Variable | Value for the demo laptop |
|---|---|
| `WEB_PORT` | `80`, or `8080` if something else (IIS on Windows) uses 80. Funnel must point at the same port |
| `COOKIE_SECURE` | `true` (keep). The phone uses HTTPS, so the cookie is saved |
| `APP_ENV` | `production` for the public link (turns off the dev-only token route). See §4 |
| `TS_AUTHKEY`, `TS_SERVE_FILE` | not used on the laptop (only the server's Tailscale container reads them) |

**Start**
```powershell
docker compose up -d --build
docker compose ps          # db and api "healthy", web "Up"
```

**Health check (run it, do not assume)**
```powershell
curl.exe -s http://localhost:8080/api/health/ready      # {"status":"ok"}
```
```bash
# Git Bash, from the repo folder: signs in once as the planner and changes nothing
SMOKE_PASSWORD='Demo@12345' bash deploy/smoke-test.sh http://localhost:8080
# every line must say ok; then again with the https:// Funnel address
```

**Reset the demo data** (deletes everything created since the last reset, including photos and logins in progress)
```powershell
docker compose down -v
docker compose up -d --build
```
Do this on the **demo morning**. The seed puts the first batch of jobs on the day the database is created and spreads the rest over that Monday to Sunday, so data from last week has no jobs for today. After a reset, check that Usman has an Assigned job dated today (planner: Schedule, or `GET /api/jobs/mine?date=<today>` as Usman).

**After a reboot or Docker restart:** the base Compose file has no restart policy, so the containers stay stopped. Run `docker compose up -d` again, then the health check. Start this at least 30 minutes before the demo.

**Stop** (after the demo): `tailscale funnel reset` (§4), then `docker compose down`.

## 4. Share it: private serve or public Funnel

The laptop uses the **laptop's own Tailscale** (host commands below). The files `deploy/tailscale/serve-private.json` and `serve-public.json` belong to the server's Tailscale container instead (`TS_SERVE_FILE`, runbook §3.2 and §3.6). They differ in one line: `"AllowFunnel": false` or `true`.

| Mode | Who can open it | Command (host Tailscale) |
|---|---|---|
| Off | nobody | `tailscale funnel reset` |
| Private | only devices signed in to your tailnet | `tailscale serve --bg 8080` |
| Public (Funnel) | anyone with the link | `tailscale funnel --bg 8080` |

```powershell
tailscale funnel status      # shows the https://<laptop>.<tailnet>.ts.net address and whether Funnel is on
```

**Switch private → public:** `tailscale funnel --bg 8080`, then `tailscale funnel status` must say Funnel is on.
**Switch public → private:** `tailscale funnel reset`, then `tailscale serve --bg 8080`, then `tailscale funnel status` must say tailnet only.
**Stop sharing:** `tailscale funnel reset`.

(Syntax from the Tailscale CLI reference. Not run here: no Tailscale on the dry-run machine.)

If the server's container is used for the demo instead (`./deploy/ff.sh up`): set `TS_SERVE_FILE=serve-public.json` in the server `.env`, run `ff up`, and run the smoke test. Never run `tailscale funnel reset` on the server: it removes the other project's link (runbook §1).

Going public checklist:

| Done | Item | Owner |
|---|---|---|
| ☑ 2026-12-20 | Login rate limit (PR #155) is merged and in the running build | M1 |
| ☐ | Demo passwords are the ones you are happy to expose to the internet (the README lists them publicly) | M1 |
| ☐ | **Decision:** `APP_ENV=production` hides the dev token route, but the demo script's "Swagger 403 / 409" beats use that route to authorise. Pick one: production and show those beats with the UI or curl, or development and accept that anyone with the link and a valid password can mint a token | M1 + M5 |
| ☐ | `tailscale funnel status` shows Funnel on, and the smoke test passes against the `https://` address (Funnel was on and reachable on 2026-12-20 on the developer's PC; the smoke test was not run against the `https://` address) | M1 |
| ☑ 2026-12-20 | After the demo: `tailscale funnel reset` and confirm the link no longer opens (done after the phone test on the developer's PC; repeat it after the real demo) | M1 |

## 5. Phone test script (real phone, mobile data)

Do it **twice**: once now, and once on demo morning after the reset.

Setup: phone **Wi-Fi off**, mobile data on, phone not signed in to your tailnet for this run (so it behaves like the examiner's phone). Funnel on (§4). Use the `https://` address only. Never `http://192.168…` (README).

| ☐ | Step | Tap or do | You should see | Failing looks like | Needs |
|---|---|---|---|---|---|
| ☑ 2026-12-20 | 1 Open | Type the `https://….ts.net` address | Padlock, FieldForce sign-in page within a few seconds | Browser warning about the certificate; blank page or "can't be reached" → §7 | Funnel on |
| ☑ 2026-12-20 | 2 Login | `usman@fieldforce.test`, `Demo@12345`, Sign in | My day page for Usman | An error with the right password; login works but the next screen says 401 or signs you out (cookie not saved: you are on http or a different address) | main |
| ☑ 2026-12-20 | 3 GPS | **On duty** toggle; allow location when asked ("While using the app") | Toggle shows On duty. On the planner's laptop, the Live map shows Usman's dot within about a minute and it moves when you walk | No prompt and the toggle falls back to off (location blocked: browser site settings → Location → Allow, or location services are off); a banner "not HTTPS"; dot never appears (check planner is on the same address; `GET /api/locations/current`) | PRs #152 #177 #157 #163 |
| ☑ 2026-12-20 | 4 Start job | Open today's assigned job, **Start** | Status chip Started; planner Schedule updates after refresh | "You are not on duty" (go on duty first); list error 500 (PR #160 missing) | PRs #160 #152 |
| ☑ 2026-12-20 | 5 Camera | In the report, **Add photo** | Prompt for camera (or camera/picker sheet); after the shot a thumbnail | No prompt, nothing opens (permission denied: site settings → Camera; or plain http); photo too large error | Issues #89 #90 (built) |
| ☑ 2026-12-20 | 6 Signature | Draw with a finger, **Clear**, draw again | A line follows the finger smoothly, page does not scroll; Clear empties it | Page scrolls while drawing; line offset from the finger; Submit refuses an empty pad (that one is correct) | Issue #90 (built) |
| ☑ 2026-12-20 | 7 Submit | **Submit & complete** | Snackbar "saved", job Completed; planner job detail shows the photo and signature | "Pending" forever; 403 or 400 (CSRF/cookie) | #89 #90 |
| ☑ 2026-12-20 | 8 Offline | Airplane mode, submit another report, then airplane off | "1 pending", then sent once when back online | Duplicate report, or stays pending | Offline queue merged in #182. Tested on an Android phone: the tester saw "1 pending" and then it sent once; the server received one report and no duplicate |
| ☑ 2026-12-20 | 9 Off duty | **Off duty** | Map dot disappears | Pings keep arriving (privacy fault: stop and tell M5) | #152 #157. Tested on an Android phone: duty ended at 20:07:33 UTC, the map was empty and no ping arrived in the minute after |
| ☑ 2026-12-20 | 10 Battery | Note the phone's battery % at the start and after this script | Under about 10 % used | A large drop | Android phone, job #32: 56 % at the start, 54 % at the end (2 points used). The run was short: about 30 seconds from going on duty to completing the job, so a long session on duty would use more |

**Result, 2026-12-20:** steps 1 to 7 passed on the iPhone over mobile data through Funnel (run 3 in §1, job #34), and on an Android phone and the iPhone over the private link (jobs #32 and #33). Step 3: the position was confirmed with `GET /locations/current`; the Live map screen was not watched. Step 7: the planner side was checked through the API (report, photo and signature are present). Steps 8 and 9 passed on an Android phone in Chrome over the private link (job #31): offline submit showed "1 pending" and sent once, with one report on the server; Off duty emptied the map and the pings stopped. Step 10 (battery) passed on the same phone: 56 % to 54 % over a short run (job #32). Phone model: ______ (not recorded; the browser reports only "Android 10; K"). Around midnight Asia/Karachi the server ends the duty (specification §9.1), so **Start** fails with "not on duty": go on duty again.

The screen names and messages above come from the specification and the merged PRs. Adjust them to the merged UI when you run this. Record who ran it, the phone model, the browser, the date and the result next to this table when done. Steps 5, 6 and 8 cannot pass until the report and offline issues are built; say so in the demo notes if they are still open.

## 6. Battery, sleep and network settings

Run in an **administrator** PowerShell on the lead laptop, while it is **plugged in**. These change the laptop's power settings, so the lead does it, and notes the old values to put back.

```powershell
powercfg /change standby-timeout-ac 0          # never sleep on mains
powercfg /change hibernate-timeout-ac 0
powercfg /change monitor-timeout-ac 30         # screen may turn off; the app keeps running
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0   # closing the lid does nothing
powercfg /setactive SCHEME_CURRENT
```

| Done | Item | Owner |
|---|---|---|
| ☐ | Power settings above applied, and the laptop stays awake with the lid closed for 5 minutes (test it) | M1 |
| ☐ | Windows Update paused until after the demo; no restart pending; Docker Desktop and Tailscale auto-updates not due | M1 |
| ☐ | Battery saver off; power mode "Best performance" or "Balanced" on mains | M1 |
| ☐ | Wi-Fi: the network you will use is saved and connects automatically; Wi-Fi adapter power saving off; VPN or corporate proxy off (they can block Tailscale) | M1 |
| ☐ | Do-not-disturb on for laptop and phone (a notification must not cover a screen) | M5 |
| ☐ | Phone: screen timeout 5 minutes or more, battery saver off, location services on | M5 |
| ☐ | Everyone logs in once and **nobody logs out** during the demo: logout ends every session, including the phone's (demo script) | M5 |

## 7. If Funnel is down

Work down this list. Stop at the first one that works.

| | Problem | What to do |
|---|---|---|
| A | The link does not open on the phone | On the laptop: `curl.exe http://localhost:8080/api/health/ready`. If that works, `tailscale status` (online?) and `tailscale funnel status`. Then `tailscale funnel reset` and `tailscale funnel --bg 8080` again. Also check status.tailscale.com. Wait a minute for the certificate |
| B | Funnel is blocked or down but Tailscale works | Use the **private** link: `tailscale funnel reset`, then `tailscale serve --bg 8080`. The phone is signed in to the same tailnet (checklist §2), so `https://<laptop>.<tailnet>.ts.net` still opens over mobile data and is still HTTPS, so GPS and camera work |
| C | The venue's internet is down | Put the laptop on a hotspot from a **different** phone than the test phone (Funnel and serve only need the laptop to reach the internet), then run A |
| D | Everything remote fails | Run the demo on the laptop with `http://localhost:8080` and show the phone parts from the screen recording (E). Use a second laptop or browser on `localhost` only on this laptop |
| E | The phone steps fail live | Play the recording from §2 and say it is a recording |

**The LAN address is not a fallback for the phone.** The web container is published on `127.0.0.1` only, so `http://192.168.x.x` does not connect. If it were opened up, the phone would still not work: over plain HTTP the `Secure` login cookie is dropped and GPS and camera are blocked (README, CONTRIBUTING §7). Do not weaken `COOKIE_SECURE` or the port binding for the demo.

## 8. Roll back or reset

| Situation | Do |
|---|---|
| Data is messy | §3 reset: `docker compose down -v`, then `docker compose up -d --build` |
| A merge the day before broke something | `git fetch --tags`, `git checkout --detach <last good tag or commit>`, `docker compose up -d --build`, health check. Write the good commit in §2 |
| Containers stuck | `docker compose down`, then `docker compose up -d --build`; as a last resort `docker compose down -v` (loses data) |
| Stop everything after the demo | `tailscale funnel reset`; `docker compose down`; confirm the link is dead from a phone on mobile data |

Never run `docker system prune` or `tailscale funnel reset` on the **server** (runbook §1). On the lead laptop `funnel reset` is safe.

## 9. Open questions for the lead

| ☐ | Question | Owner |
|---|---|---|
| ☐ | Should the laptop add `restart: unless-stopped` for db, api and web (a one-line change per service in a laptop-only override file) so a reboot does not leave the demo down? Today it is a manual `docker compose up -d` | M1 |
| ☐ | `APP_ENV` for the public link (see §4) | M1 + M5 |
