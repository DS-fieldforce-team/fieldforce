from collections.abc import AsyncIterator
from datetime import date
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import bindparam, text

from app.core.rate_limit import limiter
from app.core.security import ACCESS_COOKIE
from app.db.engine import get_engine
from app.domain.enums import JobStatus
from app.repositories.sql_job_status import SqlJobStatusRepository
from app.repositories.sql_jobs import SqlJobRepository
from tests.fakes import hash_for_tests

pytestmark = [
    pytest.mark.integration,
    pytest.mark.asyncio(loop_scope="session"),
]

FIELD_EMAIL = "usman@fieldforce.test"
ADMIN_EMAIL = "admin@fieldforce.test"
DEMO_PASSWORD = "Demo@12345"


@pytest_asyncio.fixture(loop_scope="session")
async def api_client(mysql_database: str) -> AsyncIterator[AsyncClient]:
    from app.main import app

    limiter.reset()
    async with AsyncClient(transport=ASGITransport(app), base_url="https://test") as client:
        yield client
    limiter.reset()


@pytest_asyncio.fixture(loop_scope="session")
async def field_user_id(mysql_database: str) -> int:
    async with get_engine().begin() as connection:
        result = await connection.execute(
            text("""
                UPDATE users
                SET full_name = 'Usman Field',
                    password_hash = :password_hash,
                    role = 'FieldStaff',
                    is_active = TRUE,
                    token_version = 0
                WHERE email = :email
            """),
            {"email": FIELD_EMAIL, "password_hash": hash_for_tests(DEMO_PASSWORD)},
        )
        assert result.rowcount == 1
        user_id = await connection.scalar(
            text("SELECT id FROM users WHERE email = :email"), {"email": FIELD_EMAIL}
        )
    assert user_id is not None
    return int(user_id)


@pytest_asyncio.fixture(loop_scope="session")
async def admin_token(api_client: AsyncClient) -> str:
    response = await api_client.post(
        "/api/auth/login",
        json={"email": ADMIN_EMAIL, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200
    token = response.cookies.get(ACCESS_COOKIE)
    assert token is not None
    return token


async def _login_field_user(client: AsyncClient) -> str:
    response = await client.post(
        "/api/auth/login",
        json={"email": FIELD_EMAIL, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200
    token = response.cookies.get(ACCESS_COOKIE)
    assert token is not None
    return token


async def _assert_old_token_revoked(client: AsyncClient, token: str, user_id: int) -> None:
    response = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    async with get_engine().connect() as connection:
        version = await connection.scalar(
            text("SELECT token_version FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        )
    assert version == 1


@pytest.mark.parametrize(
    ("method", "path", "body", "expected_status"),
    [
        pytest.param(
            "PUT",
            "/api/users/{user_id}",
            {
                "fullName": "Usman Field",
                "email": FIELD_EMAIL,
                "role": "FieldStaff",
                "isActive": False,
            },
            200,
            id="deactivation",
        ),
        pytest.param(
            "PUT",
            "/api/users/{user_id}",
            {
                "fullName": "Usman Field",
                "email": FIELD_EMAIL,
                "role": "Planner",
                "isActive": True,
            },
            200,
            id="role-change",
        ),
        pytest.param(
            "POST",
            "/api/users/{user_id}/reset-password",
            {"newPassword": "New-Demo-Password1"},
            204,
            id="password-reset",
        ),
    ],
)
async def test_user_security_changes_revoke_their_database_backed_token(
    api_client: AsyncClient,
    admin_token: str,
    field_user_id: int,
    method: str,
    path: str,
    body: dict[str, str | bool],
    expected_status: int,
) -> None:
    field_token = await _login_field_user(api_client)
    auth_headers = {"Authorization": f"Bearer {field_token}"}
    assert (await api_client.get("/api/auth/me", headers=auth_headers)).status_code == 200

    response = await api_client.request(
        method,
        path.format(user_id=field_user_id),
        headers={"Authorization": f"Bearer {admin_token}"},
        json=body,
    )

    assert response.status_code == expected_status
    await _assert_old_token_revoked(api_client, field_token, field_user_id)


async def test_job_assignment_persists_history_and_rejects_a_stale_version(
    mysql_database: str,
) -> None:
    async with get_engine().connect() as connection:
        site_id = await connection.scalar(
            text("SELECT id FROM sites WHERE name = :name"),
            {"name": "FF50-Nishat Mill 1"},
        )
        worker_id = await connection.scalar(
            text("SELECT id FROM users WHERE email = :email"), {"email": FIELD_EMAIL}
        )
        planner_id = await connection.scalar(
            text("SELECT id FROM users WHERE email = :email"),
            {"email": "planner@fieldforce.test"},
        )
        assert site_id is not None
        assert worker_id is not None
        assert planner_id is not None
        inserted_job = await connection.execute(
            text("""
                INSERT INTO jobs (
                    title, description, site_id, job_date, window_start, window_end,
                    priority, status
                )
                VALUES (:title, 'Integration fixture job', :site_id, CURRENT_DATE,
                        '09:00', '10:00', 'Normal', 'Created')
            """),
            {"title": f"Integration job {uuid4()}", "site_id": site_id},
        )
        job_id = inserted_job.lastrowid
        assert job_id is not None
        await connection.commit()
        try:
            repository = SqlJobStatusRepository(connection)
            assigned = await repository.change_assignment(
                job_id,
                JobStatus.CREATED,
                JobStatus.ASSIGNED,
                worker_id,
                1,
                planner_id,
                "Assigned to Usman Field",
            )
            stale_update = await repository.change_assignment(
                job_id,
                JobStatus.CREATED,
                JobStatus.ASSIGNED,
                worker_id,
                1,
                planner_id,
                "Stale assignment",
            )
            snapshot = await repository.get_snapshot(job_id)
            history = await repository.get_history(job_id)

            assert assigned is True
            assert stale_update is False
            assert snapshot is not None
            assert (snapshot.status, snapshot.version, snapshot.assigned_to) == (
                JobStatus.ASSIGNED,
                2,
                worker_id,
            )
            assert len(history) == 1
            assert history[0].changed_by == "Sana Planner"
            assert history[0].note == "Assigned to Usman Field"
        finally:
            await connection.execute(
                text("DELETE FROM jobs WHERE id = :job_id"), {"job_id": job_id}
            )
            await connection.commit()


async def test_overdue_filter_keeps_only_open_jobs_whose_window_has_passed(
    mysql_database: str,
) -> None:
    """Same rule as the dashboard: not Completed/Failed and the window end is in the past."""
    past, future = "2000-01-01", "2999-12-31"
    async with get_engine().connect() as connection:
        site_id = await connection.scalar(
            text("SELECT id FROM sites WHERE name = :name"), {"name": "FF50-Nishat Mill 1"}
        )
        assert site_id is not None
        job_ids = []
        for status, day in (("Created", past), ("Completed", past), ("Created", future)):
            inserted = await connection.execute(
                text("""
                    INSERT INTO jobs (
                        title, description, site_id, job_date, window_start, window_end,
                        priority, status
                    )
                    VALUES (:title, 'Overdue filter fixture', :site_id, :day,
                            '09:00', '10:00', 'Normal', :status)
                """),
                {
                    "title": f"Overdue fixture {uuid4()}",
                    "site_id": site_id,
                    "day": day,
                    "status": status,
                },
            )
            job_ids.append(inserted.lastrowid)
        await connection.commit()
        try:
            repository = SqlJobRepository(connection)
            old_day, far_day = date(2000, 1, 1), date(2999, 12, 31)
            overdue_past, past_total = await repository.list_jobs(
                old_day, old_day, None, None, False, 50, 0, overdue=True
            )
            all_past, all_past_total = await repository.list_jobs(
                old_day, old_day, None, None, False, 50, 0
            )
            overdue_future, future_total = await repository.list_jobs(
                far_day, far_day, None, None, False, 50, 0, overdue=True
            )

            # Created on a past day: overdue. Completed on the same day: not. Future: not.
            assert [job.id for job in overdue_past] == [job_ids[0]]
            assert past_total == 1
            assert overdue_past[0].is_overdue is True
            assert {job.id for job in all_past} == {job_ids[0], job_ids[1]}
            assert all_past_total == 2
            assert overdue_future == []
            assert future_total == 0
        finally:
            await connection.execute(
                text("DELETE FROM jobs WHERE id IN :ids").bindparams(
                    bindparam("ids", expanding=True)
                ),
                {"ids": job_ids},
            )
            await connection.commit()


async def test_a_new_user_must_change_the_password_an_administrator_set(
    api_client: AsyncClient, admin_token: str
) -> None:
    email = f"temp-{uuid4().hex[:8]}@fieldforce.test"
    created = await api_client.post(
        "/api/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "fullName": "Temp Worker",
            "email": email,
            "password": "Temporary-Pass-1",
            "role": "FieldStaff",
        },
    )
    assert created.status_code == 201

    login = await api_client.post(
        "/api/auth/login", json={"email": email, "password": "Temporary-Pass-1"}
    )
    headers = {"Authorization": f"Bearer {login.cookies[ACCESS_COOKIE]}"}
    assert (await api_client.get("/api/auth/me", headers=headers)).json()["mustChangePassword"]

    changed = await api_client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"currentPassword": "Temporary-Pass-1", "newPassword": "My-Own-Password-2"},
    )
    assert changed.status_code == 200
    fresh = {"Authorization": f"Bearer {changed.cookies[ACCESS_COOKIE]}"}
    assert (await api_client.get("/api/auth/me", headers=fresh)).json()[
        "mustChangePassword"
    ] is False
    assert (await api_client.get("/api/auth/me", headers=headers)).status_code == 401
    wrong = await api_client.post(
        "/api/auth/login", json={"email": email, "password": "Temporary-Pass-1"}
    )
    assert wrong.status_code == 401
