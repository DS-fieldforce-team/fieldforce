# ADR-0002: Schema-first raw-SQL migrations applied by Alembic

- **Status:** Accepted (revised 14 Dec 2026: Alembic replaces DbUp — see ADR-0008)
- **Date:** 2026-12-13

## Context
We have no ORM models, so there is nothing to autogenerate migrations from. The README must create the database on a clean machine, and five people will change the schema.

## Decision
Alembic migrations in `backend/migrations/versions/`, each `upgrade()` running raw SQL with `op.execute()`. The API container runs `alembic upgrade head` before starting Uvicorn. Merged migrations are never edited. Revision ids are sequential (`0001`, `0002`, …) so clashes are visible in PRs.

## Alternatives considered
- `init.sql` mounted into the MySQL container — runs only once on an empty volume; later changes are lost.
- Alembic autogenerate — needs ORM metadata, which we deliberately don't have.

## Consequences
`docker compose up` always brings the schema up to date, and `alembic downgrade -1` is available while developing. Two PRs with the same revision number must be renumbered before merge.
