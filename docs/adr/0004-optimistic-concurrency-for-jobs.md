# ADR-0004: Optimistic concurrency on jobs (two planners, one job)

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Two planners can open the same job and assign it to different people. The brief asks us to decide deliberately what happens.

## Decision
`jobs.version` integer. Every update/assign sends the version it read; `UPDATE … WHERE id=@id AND version=@version`. Zero rows → 409 `CONCURRENT_MODIFICATION`; UI shows who changed it and offers Reload. First write wins.

## Alternatives considered
- Last write wins — silent data loss; exactly the bug the brief warns about.
- Pessimistic locks (job "checked out" while editing) — stale locks when a planner closes the tab.

## Consequences
Every job write path must carry `version`. Unit + integration tests cover the conflict path.
