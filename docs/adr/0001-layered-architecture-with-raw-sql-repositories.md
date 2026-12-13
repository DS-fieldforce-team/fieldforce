# ADR-0001: Layered architecture with hand-written SQL repositories behind interfaces

- **Status:** Accepted (revised 14 Dec 2026 for FastAPI — see ADR-0008)
- **Date:** 2026-12-13
- **Deciders:** whole team

## Context
The brief originally mandated .NET + Dapper + MySQL; the teacher approved FastAPI on the condition that we keep writing our own SQL. 25 marks go to layering and separation of concerns. Five people work in parallel and each must explain their layer in the viva.

## Decision
Four layers inside `backend/app/`:
- `api/routes` — HTTP only: validate input (Pydantic), run auth dependencies, call a service, return a model.
- `services` — business rules, `JobStateMachine`, transactions.
- `repositories` — **hand-written SQL** through SQLAlchemy Core `text()` with bound parameters; each has a `typing.Protocol` interface in `repositories/base.py`.
- `domain` — enums and domain exceptions.

Services depend only on the Protocols and receive implementations through FastAPI `Depends`. `sqlalchemy.orm` is forbidden (CI check).

## Alternatives considered
- **SQLAlchemy ORM / SQLModel** — less code, but the library writes the SQL; drops the learning goal the Dapper requirement protects and the teacher's condition.
- **Everything in route functions** — fastest to start, weakest architecture marks; untestable without a database.
- **Full Clean Architecture with CQRS** — more ceremony than a 7-day project can carry.

## Consequences
Services are unit-testable with fake repositories. More files than a flat app. The dependency rule must be checked in review.
