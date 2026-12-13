# ADR-0008: Python FastAPI instead of .NET for the backend

- **Status:** Accepted — **approved by the course teacher, 14 Dec 2026**
- **Date:** 2026-12-14
- **Deciders:** whole team; approved by the DI-322 instructor

## Context
The handout makes .NET Core with Dapper mandatory for Project 3. Our group studies Data Science and is aiming at Python backend and AI engineering careers. With six days to build and an individual viva on the code each of us writes, being fluent in the language matters for both speed and the viva.

## Decision
Backend in **Python 3.12 + FastAPI**. To keep the learning goal of the Dapper requirement, all data access is **hand-written, parameterised SQL** through SQLAlchemy Core `text()` in a repository layer — **no ORM**. Migrations with Alembic running raw SQL. Angular, MySQL, Swagger, the layering, the API contract and every deliverable are unchanged.

## What changed in the design
| Before (.NET) | Now (FastAPI) |
|---|---|
| ASP.NET Core controllers | FastAPI routers |
| Dapper | SQLAlchemy Core `text()` + Pydantic row mapping |
| DbUp | Alembic (raw SQL migrations) |
| FluentValidation | Pydantic v2 models |
| `[Authorize(Roles)]`, `OnTokenValidated` | `Depends(get_current_user)`, `Depends(require_role(...))` |
| ASP.NET Antiforgery | own `verify_csrf` dependency (HMAC-signed double-submit) |
| BCrypt.Net | `bcrypt` |
| Serilog | structlog + asgi-correlation-id |
| Hosted services | APScheduler jobs |
| xUnit / NSubstitute | pytest / fake repositories / httpx |
| Swashbuckle | FastAPI's built-in OpenAPI + Swagger UI |

## Alternatives considered
- **Stay on .NET** — matches the handout exactly; slower for a team that writes Python daily, and riskier in the viva.
- **FastAPI + SQLAlchemy ORM** — less code, but drops hand-written SQL, which was the teacher's condition.

## Consequences
- The security design (ADR-0003) is unchanged; only its implementation moved to FastAPI dependencies.
- The teacher may hold the result to a higher bar because we changed the stack — the hand-written SQL rule is enforced in CI.
- FastAPI returns 422 for validation errors by default; we override it to our 400 ProblemDetails shape so the frontend contract stays the same.
