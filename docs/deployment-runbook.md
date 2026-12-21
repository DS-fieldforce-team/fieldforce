# Deployment Runbook — FieldForce

> Step-by-step instructions for running FieldForce on the always-on server. The reasons behind each choice are in [ADR-0007](adr/0007-tailscale-funnel-for-demo.md).
> **Owner:** M1 — Maaz Hameed. Host-specific details (other projects on the host, their ports and links) are kept in `private/server-notes.local.md`, which is never committed.

---

## 0. Summary

| Item | Value |
|---|---|
| Host | Existing EC2 instance (2 vCPU / 8 GB), shared with another, unrelated project |
| How FieldForce runs | Its own Compose project: `docker compose -p fieldforce` (always through `deploy/ff.sh`) |
| URL | `https://fieldforce.<tailnet>.ts.net` via its own Tailscale sidecar container. Private (your tailnet devices only) until you switch it to public (step 3.6) |
| Ports on the host | `127.0.0.1:8081` only (health checks). No inbound security-group rule needed for the app |
| Resource caps | db 512 MB · api 384 MB · web 64 MB · tailscale 128 MB · 1 CPU each · logs 10 MB × 3 |
| Deploys | GitHub Actions `deploy` workflow → SSH → `git pull && ./deploy/ff.sh up` |
| Extra cost | None (the instance is already running) |

## 1. Safety rules (read before touching the server)

The server runs another project. These rules keep the two fully separate.

**Always**
- Manage FieldForce only with `./deploy/ff.sh` (alias `ff`). It is hard-wired to the `fieldforce` project.
- Keep `deploy/shell-guards.sh` sourced in `~/.bashrc` (step 3.3).
- Back up before risky changes: `ff backup`.

**Never on this server**
| Command | Why |
|---|---|
| `tailscale funnel reset`, `tailscale serve reset`, `tailscale down`, `tailscale logout` | Removes or breaks the **other project's** public link |
| `docker system prune …`, `docker volume prune`, `docker network prune` | Can delete the **other project's** data |
| `docker compose down -v` without `-p fieldforce` | Can delete the wrong project's volumes |
| `sudo docker …` | Bypasses the shell guards; your user is already in the `docker` group |
| Stopping or rebooting the EC2 instance while either project must be online | Takes **both** projects down |

The shell guards block the first three groups unless you type the host's name. They protect against accidents, not deliberate misuse.

## 2. One-time Tailscale setup (admin console)

1. **Access controls** → add the tag and the Funnel permission to the tailnet policy:
   ```json
   {
     "tagOwners": { "tag:fieldforce": ["autogroup:admin"] },
     "nodeAttrs": [ { "target": ["tag:fieldforce"], "attr": ["funnel"] } ]
   }
   ```
   (Merge into the existing policy; keep any rules that are already there.)
2. **Settings → Keys → Generate auth key**: reusable **off**, ephemeral **off**, tags **`tag:fieldforce`**. Copy it once; it goes into the server `.env` as `TS_AUTHKEY`.
3. **DNS**: MagicDNS and HTTPS certificates must be enabled (they already are if Funnel works for anything on the tailnet).

## 3. One-time server setup

### 3.1 Get the code
```bash
ssh -i <key>.pem ubuntu@<server-ip>
git clone https://github.com/DS-fieldforce-team/fieldforce.git ~/fieldforce
cd ~/fieldforce
```

### 3.2 Production `.env` (server only — never committed)
```bash
cp .env.example .env
nano .env
```
Set at least:
| Variable | Production value |
|---|---|
| `MYSQL_ROOT_PASSWORD` | new strong password (`openssl rand -base64 24`) |
| `DATABASE_URL` | same password inside the URL |
| `JWT_SECRET` | new value (`openssl rand -base64 48`) — **not** the development one |
| `APP_ENV` | `production` (disables `/auth/token`) |
| `COOKIE_SECURE` | `true` |
| `TS_AUTHKEY` | the key from step 2 |
| `TS_SERVE_FILE` | `serve-private.json` (default, tailnet only). Change to `serve-public.json` only in step 3.6 |

```bash
chmod 600 .env
```

### 3.3 Install the shell guards and the `ff` alias
```bash
echo 'source ~/fieldforce/deploy/shell-guards.sh' >> ~/.bashrc
source ~/.bashrc
docker volume prune      # should ask for the hostname → answer anything else → "cancelled"
```

### 3.4 First start
```bash
ff up          # builds and starts db, api, web, tailscale
ff ps          # all services "running" / "healthy"
ff health      # → ok
ff logs tailscale   # look for the funnel URL https://fieldforce.<tailnet>.ts.net
```
Check it from outside with the smoke test (private address first; use a device signed in to your tailnet):
```bash
SMOKE_PASSWORD='<password of planner@fieldforce.test>' ./deploy/smoke-test.sh https://fieldforce.<tailnet>.ts.net
```
Every line must say `ok`. It signs in once and changes nothing. Then open the URL on a phone signed in to your tailnet: login, GPS prompt, camera and signature must work.

### 3.6 Going public
Only when the login rate limit (#41) is merged and the demo passwords are as you want them on the open internet:
1. In the server `.env` set `TS_SERVE_FILE=serve-public.json`, then `ff up`.
2. Run the smoke test again with the same URL. Every line must say `ok`.
3. Open the URL on a phone **on mobile data** (not on your tailnet): login, GPS prompt, camera and signature must all work.
To go private again set `TS_SERVE_FILE=serve-private.json` and run `ff up`.

### 3.5 Keep the other project's monitoring blind to FieldForce
Host-wide collectors (container metrics, Docker log discovery) of the other project see all containers by default. Filter them to their own Compose project label. Exact snippets: `private/server-notes.local.md`. Afterwards, confirm its dashboards show no `fieldforce-*` containers.

## 4. Routine deploys

Only tagged releases of `main` go to production ([ADR-0009](adr/0009-branching-and-release-strategy.md)).


**From GitHub (normal way):** Actions → **Deploy to EC2** → *Run workflow* (deploys `main`), or push a tag `v1.0.0` (deploys that tag).
The workflow runs `git pull && ./deploy/ff.sh up` and then waits for `/api/health/ready`.

**Required GitHub secrets** (repo Settings → Secrets and variables → Actions, environment `production`):
| Secret | Value |
|---|---|
| `EC2_TAILSCALE_HOST` | the **host's** Tailscale IP (`100.x.y.z`, from `tailscale ip -4` on the server) |
| `EC2_USER` | `ubuntu` |
| `EC2_SSH_KEY` | a **dedicated deploy key** (private part); its public part in the server's `~/.ssh/authorized_keys` |
| `TS_OAUTH_CLIENT_ID` / `TS_OAUTH_SECRET` | Tailscale OAuth client with the `auth_keys` scope and tag `tag:ci` |

**Why over Tailscale:** the security group allows SSH only from the lead's IP, and GitHub's runners use changing IPs. The workflow joins the tailnet as a short-lived `tag:ci` machine and SSHes to the host's private Tailscale address, so **no inbound port is opened to the internet**. Add to the tailnet policy:
```json
{
  "tagOwners": { "tag:ci": ["autogroup:admin"] },
  "grants":   [ { "src": ["tag:ci"], "dst": ["<host-tailscale-ip>"], "ip": ["tcp:22"] } ]
}
```
**Manual deploy** (always works from the lead's laptop): `ssh ubuntu@<server-ip> 'cd ~/fieldforce && git pull && ./deploy/ff.sh up && ./deploy/ff.sh health'`.

**After every deploy:** `ff health` → ok, open the public URL, and confirm the other project is still healthy.

## 5. `ff` command reference

| Command | Does |
|---|---|
| `ff up` | build and start or update FieldForce |
| `ff ps` | list FieldForce containers |
| `ff logs api` | follow one service's logs |
| `ff health` | check the API is ready |
| `ff restart` | restart FieldForce |
| `ff stop` | stop FieldForce, keep data |
| `ff backup` | dump the database to `backups/` |
| `ff demo-data` | load a month of demo jobs (re-runnable; only touches jobs titled "DEMO "). Also a checkbox on the "Deploy to EC2" workflow |
| `ff destroy` | remove FieldForce **and its data** (asks twice) |

## 6. Rollback
```bash
cd ~/fieldforce
git fetch --tags && git checkout --detach v1.0.0    # last good tag
ff up && ff health
```
Database changes are forward-only migrations; restore data from `backups/` only if a migration damaged it:
`set -a; source .env; set +a; docker compose -p fieldforce exec -T db sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' < backups/<file>.sql`

## 7. Stopping or removing a project

Either project can be stopped at any time without affecting the other.

**Pause FieldForce** (other project keeps running):
```bash
cd ~/fieldforce && ff backup && ff stop     # start again later with: ff up
```

**Remove FieldForce permanently** (after grading):
```bash
cd ~/fieldforce && ff backup && ff destroy
```
Then in the Tailscale admin console → Machines → delete **`fieldforce`**, and revoke its auth key.

**If the other project is shut down first:** FieldForce keeps running unchanged on its own link. Steps for the other project are in `private/server-notes.local.md` (always `docker compose down` **without** `-v`, and remove only its own Funnel entry).

**Downsize afterwards** (only FieldForce left): EC2 → instance → Stop → Actions → Instance settings → Change instance type → `t3.small` → Start. The Tailscale URL stays the same; only the SSH IP changes (update the security-group rule and `EC2_HOST`).

## 8. Troubleshooting

| Symptom | Check / fix |
|---|---|
| Public URL doesn't load | `ff ps` (tailscale running?), `ff logs tailscale` (auth key expired? funnel not allowed for `tag:fieldforce`?) |
| `ff health` fails | `ff logs api` (bad `DATABASE_URL`? `JWT_SECRET` too short → API refuses to start) |
| Login works on laptop, not on phone | Phone must use the HTTPS Tailscale URL, never an IP |
| Smoke test says login returns 400 | Something in front of nginx changed the `Host` header, so it no longer matches the browser address. Check `ff logs web`, and tell M1: the fix is in `frontend/nginx.conf` |
| Server slow | `docker stats --no-stream` — FieldForce containers stay under their caps; check the other project |
| Disk filling | `df -h /`; logs are rotated; remove old backups in `~/fieldforce/backups/`. Do **not** use `docker system prune` |

## 9. Emergency: a bad version is stuck in people's browsers

Normal deploys reach browsers by themselves: `index.html`, `ngsw.json` and `ngsw-worker.js` are served with `Cache-Control: no-cache` (see `frontend/nginx.conf`), and the app switches to a new version at the next screen change. If a broken version ever ships and the normal path cannot fix it, use Angular's safety worker, which makes every browser unregister the service worker and clear its caches:

1. In `frontend/nginx.conf` add, above `location /`:
   ```nginx
   location = /ngsw-worker.js { alias /usr/share/nginx/html/safety-worker.js; add_header Cache-Control "no-cache"; }
   ```
2. Redeploy (`ff up`). Browsers pick it up on their next visit and reset themselves.
3. Remove the block again and redeploy once the fixed version is live.
