# ADR-0007: Docker Compose everywhere; always-on EC2 host with its own Tailscale Funnel identity

- **Status:** Accepted (revised 14 Dec 2026)
- **Date:** 2026-12-13
- **Deciders:** whole team
- **Owner / viva:** M1 — Maaz Hameed

## Context
- The README must let the examiner run the system on a clean machine (`docker compose up`).
- The examiner should also be able to **open a link at any time** after submission, including on a phone.
- Phone browsers only allow GPS, camera and `Secure` cookies on **HTTPS**.
- Tailscale Funnel is only a tunnel: the link works only while the machine running the app is on.
- The lead has an always-on EC2 instance (2 vCPU / 8 GB) that already runs another, unrelated project. Reusing it costs nothing extra, but FieldForce must be fully independent of it: its own URL, containers, network, volumes and resource limits.

## Decision
1. **Docker Compose is the only way the app runs**, locally and on the server.
2. **Host:** the lead's existing EC2 instance, running FieldForce as its own Compose project (`docker compose -p fieldforce`).
3. **Public HTTPS URL: a Tailscale sidecar container** (`tailscale/tailscale` image) inside the FieldForce project, joining the tailnet as its own machine named **`fieldforce`**, with Funnel enabled on port 443 and proxying to the `web` container over the Compose network. Result: **`https://fieldforce.<tailnet>.ts.net`** — no port suffix, nothing shared with other apps on the host.
   - Auth key (`TS_AUTHKEY`) is created in the Tailscale admin console, tagged `tag:fieldforce`, and stored only in the server's `.env`.
   - The tailnet policy gives `tag:fieldforce` the `funnel` node attribute.
   - Sidecar state is kept in a named volume so the URL survives restarts.
4. **Deploys from GitHub:** the `deploy` workflow (manual + on tag `v*`) joins the tailnet as an ephemeral `tag:ci` machine, SSHes to the host's **Tailscale** address (the security group stays closed to the internet) and runs `git pull && ./deploy/ff.sh up`.

Operational steps: [deployment runbook](../deployment-runbook.md). Production overrides: `docker-compose.prod.yml`.
5. **Backup for the live demo:** the lead's laptop with the same Compose setup and `tailscale funnel --bg 80`.

```yaml
# docker-compose.prod.yml (excerpt)
services:
  tailscale:
    image: tailscale/tailscale:stable
    hostname: fieldforce
    environment:
      TS_AUTHKEY: ${TS_AUTHKEY}
      TS_HOSTNAME: fieldforce
      TS_STATE_DIR: /var/lib/tailscale
      TS_SERVE_CONFIG: /config/${TS_SERVE_FILE:-serve-private.json}
    volumes:
      - ts-state:/var/lib/tailscale
      - ./deploy/tailscale:/config:ro
    restart: unless-stopped
    mem_limit: 128m
volumes:
  ts-state:
```

```json
// deploy/tailscale/serve-public.json (serve-private.json is the same with "AllowFunnel" false)
{
  "TCP": { "443": { "HTTPS": true } },
  "Web": { "${TS_CERT_DOMAIN}:443": { "Handlers": { "/": { "Proxy": "http://web:80" } } } },
  "AllowFunnel": { "${TS_CERT_DOMAIN}:443": true }
}
```

## Shared-host safety (enforced, not just documented)

**1. One entry point.** On the server, FieldForce is managed only with `deploy/ff.sh` (aliased `ff`): `ff up`, `ff ps`, `ff logs api`, `ff health`, `ff backup`, `ff stop`. It always uses `-p fieldforce` and this repo's Compose files, so it cannot reach any other project. `ff destroy` is the only command that deletes data and asks for confirmation twice. The deploy workflow calls `ff up`.

**2. Shell guards.** `deploy/shell-guards.sh` is sourced from the server's `~/.bashrc`. It intercepts `docker system/volume/network/container prune`, `docker volume rm`, `docker rm -f`, `docker kill`, `docker compose down -v` (unless it targets `-p fieldforce`), and `tailscale funnel reset`, `serve reset`, `down`, `logout`. Each one runs only after typing the host's name. These guards prevent accidents, not deliberate misuse: anyone in the `docker` group still controls the whole host.

**3. Isolation in the opposite direction.** Host-wide monitoring and log collectors run by other projects (container metrics and Docker log discovery) see every container on the host by default. Their configuration filters to their own Compose project label (`com.docker.compose.project`), so FieldForce containers and logs do not appear in them. FieldForce itself runs no host-wide collectors.

### Rules
| Rule | Why |
|---|---|
| Always use `docker compose -p fieldforce ...` from `~/fieldforce` | Containers, networks and volumes stay prefixed `fieldforce-` and separate |
| `docker-compose.prod.yml` sets `mem_limit` (db 512m, api 384m, web 64m, tailscale 128m), `cpus: 1.0`, `restart: unless-stopped`, json-file log rotation (`max-size: 10m`, `max-file: 3`) | FieldForce can never starve other workloads of RAM, CPU or disk |
| MySQL publishes **no** host port; `web` is published only on `127.0.0.1:8081` (for the deploy health check) | No port clashes with anything else on the host |
| **Never** run `tailscale funnel reset` on the host itself, `docker system prune -a --volumes` or `docker volume prune` | They affect other projects on the host |
| Never run `docker compose down -v` without `-p fieldforce` | Could remove the wrong project's volumes |

## Isolation verdict (checked 14 Dec 2026)
| Concern | Protection | Result |
|---|---|---|
| FieldForce seeing the other project | FieldForce runs no monitoring or log collectors | Isolated |
| The other project's monitoring seeing FieldForce | Its collectors filter to their own Compose project label | Isolated once applied |
| Containers reaching each other | Separate Compose projects = separate Docker networks | Isolated |
| Ports, volumes, data | Only `127.0.0.1:8081` published; DB unexposed; `fieldforce-` prefixed volumes | Isolated |
| Public URLs | Separate Tailscale machines | Isolated |
| RAM / CPU / disk | `mem_limit`, `cpus: 1.0`, log rotation; 5.2 GB RAM and 40 GB disk free when measured | Bounded |
| Human error | `ff` script + tested shell guards | Guarded (accidents, not misuse) |

**Still shared by design:** the machine itself. An instance stop, reboot or Docker daemon restart affects every project on it; all services use `restart: unless-stopped` so they return together. `sudo docker` bypasses the shell guards, so it is not used on this host.

## Viva checklist (M1)
- Why can't FieldForce's deploy break the other project? → `ff` only ever runs `docker compose -p fieldforce`, a separate project with its own network and volumes.
- Why does the teacher's link not reveal the other project? → FieldForce has its own Tailscale identity (`fieldforce`), so the URL and certificate are its own.
- What stops FieldForce from eating the server's memory? → `mem_limit` and `cpus` per container in `docker-compose.prod.yml`.
- What still isn't isolated? → The host itself: a reboot affects both.

## Alternatives considered
- Laptop + Funnel only — link dies when the laptop sleeps or goes offline.
- Funnel on the host's own Tailscale identity on another port — works, but the URL carries the host's name and a port suffix.
- New dedicated instance — clean but adds cost.
- Elastic IP + domain + Let's Encrypt — more setup and a domain to buy.

## Consequences
- No extra cost on the existing instance; after grading, remove the stack and the `fieldforce` machine from the tailnet.
- The production `.env` holds `TS_AUTHKEY`, a different `JWT_SECRET` and DB password, and `APP_ENV=production`.
