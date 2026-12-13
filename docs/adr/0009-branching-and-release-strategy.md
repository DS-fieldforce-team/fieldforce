# ADR-0009: Trunk-based development with tagged releases (no dev/staging/prod branches)

- **Status:** Accepted
- **Date:** 2026-12-14
- **Deciders:** whole team
- **Owner / viva:** M1 — Maaz Hameed

## Context
Five people build the system in about six days. The handout warns that teams who build parts separately and join them late find on 21 December that the parts do not fit. We need review, automated checks and a controlled path to production, without spending the short time on merging between long-lived branches.

## Decision
**Trunk-based development:**
```
feat/42-login ──┐
feat/43-jobs  ──┼── PR (1 review + CI + security tests) ──► main ── tag v1.2.0 ──► production
fix/51-map    ──┘                                       (always runnable)    (deploy workflow, lead approves)
```
- **`main`** is the only long-lived branch: protected, CI and one approval required, squash-merge only, linear history.
- **One short-lived branch per issue** (`feat/`, `fix/`, `docs/`, `chore/`, `test/`, `refactor/`, `ci/` + issue number), merged **within a day**.
- **Environments come from where the code runs, not from branches:**
  | Environment | What | How |
  |---|---|---|
  | Development | each member's laptop | `docker compose up` on their branch |
  | Staging | `main` | everyone runs `main` daily; 21:00 end-to-end click-through |
  | Production | a **`v*` tag** of `main` | deploy workflow, approval by the lead (GitHub environment `production`) |
- **Versions:** SemVer tags (`v0.1.0` at M0, `v1.0.0` at release); release notes generated from Conventional Commit PR titles.
- **Hotfix:** `fix/` branch → PR → `main` → new patch tag (`v1.0.1`). No separate hotfix branch.

## Alternatives considered
- **GitFlow / dev → staging → prod branches** — every change is merged two or three extra times; long-lived branches drift and conflicts surface late. Adds no safety we don't already get from CI, reviews and tag-gated deploys. Rejected for a 6-day, 5-person project.
- **Pushing straight to `main`** — fast, but no review, no CI gate, and no clear ownership trail for the individual viva. Rejected.
- **A deployed staging environment** (second Compose project auto-deployed from `main`) — useful, but costs setup time (own Tailscale identity, auth key, auto-deploy). **Deferred:** added only if the team finishes early (≈19 Dec), as a "beyond the brief" item.

## Consequences
- Integration problems appear the same day they are created, not at the end.
- `main` must always run: a red CI or a broken click-through is fixed before new features merge.
- Production only changes when the lead tags and approves, so the teacher's link is never broken by a half-finished merge.
