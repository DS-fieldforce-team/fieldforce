# ADR-0006: Offline outbox in IndexedDB with idempotent server endpoints

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Field staff lose signal often. The brief gives real credit for storing work and sending it later.

## Decision
PWA app shell + IndexedDB outbox for status changes and reports, replayed on reconnect. Each request carries a client-generated `clientRequestId`; the server stores it and returns the original result for duplicates.

## Alternatives considered
- Background Sync API — not supported on iOS Safari.
- Just showing an error — loses marks and work.

## Consequences
Server endpoints for start/complete/fail/report must be idempotent. Rejected replays go to a "needs attention" list.
