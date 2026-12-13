# ADR-0005: Polling instead of WebSockets for the live map

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
The planner's map must show current positions. Pings arrive every 30 s, so "live" means within ~30 s.

## Decision
Map polls `GET /api/locations/current` every 15 s while visible (paused when the tab is hidden).

## Alternatives considered
- SignalR — truly real-time, but adds a hub, connection handling through nginx and Tailscale, and more viva surface for little visible gain.

## Consequences
Simple and robust through proxies. Listed as "next month" upgrade in the spec.
