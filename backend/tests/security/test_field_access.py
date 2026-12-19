import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_db
from app.domain.enums import JobStatus
from app.main import create_app
from app.repositories.base import CurrentUser
from tests.fakes import PLANNER, WORKER
from tests.security.test_job_status_routes import post, repo_with


@pytest.mark.parametrize("actor", [WORKER, PLANNER])
async def test_z2_z3_restricted_management_routes(actor: CurrentUser) -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: None
    paths = ["GET users", "GET users/1", "POST users", "PUT users/1", "POST users/1/reset-password"]
    if actor == WORKER:
        paths += [
            "GET customers",
            "POST customers",
            "PUT customers/1",
            "DELETE customers/1",
            "GET jobs",
            "GET jobs/schedule",
            "POST jobs",
            "PUT jobs/1",
            "DELETE jobs/1",
            "POST jobs/1/assign",
            "POST jobs/1/unassign",
            "GET sites",
            "POST sites",
            "PUT sites/1",
            "DELETE sites/1",
            "GET locations/current",
            "GET dashboard/summary",
            "GET dashboard/attention",
        ]
    async with AsyncClient(transport=ASGITransport(app), base_url="https://test") as client:
        for route in paths:
            method, path = route.split()
            response = await client.request(method, "/api/" + path)
            assert response.status_code == 403, route


@pytest.mark.parametrize("field,value", [("role", "Admin"), ("is_active", True)])
async def test_z6_extra_identity_fields_do_not_change_the_job(field: str, value: object) -> None:
    repo = repo_with(JobStatus.ASSIGNED)
    response = await post("1/start", WORKER, repo, **{field: value})
    assert response.status_code == 400
    assert repo.changes == []
