from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_site_service
from app.domain.enums import Role
from app.domain.exceptions import InUseError
from app.main import app
from app.repositories.base import CurrentUser, Site
from app.services.site_service import SiteService


@dataclass
class FakeSiteRepository:
    sites: dict[int, Site] = field(
        default_factory=lambda: {
            1: Site(
                id=1,
                customer_id=1,
                name="Alpha Depot",
                address="1 Main Road",
                latitude=31.5,
                longitude=74.3,
            ),
            2: Site(
                id=2,
                customer_id=1,
                name="Beta Depot",
                address="2 Main Road",
                latitude=31.6,
                longitude=74.4,
            ),
            3: Site(
                id=3,
                customer_id=2,
                name="Alpha Annex",
                address="3 Side Road",
                latitude=32.0,
                longitude=75.0,
            ),
        }
    )
    customers: set[int] = field(default_factory=lambda: {1, 2})
    job_assignees: dict[int, set[int]] = field(default_factory=dict)
    sites_with_jobs: set[int] = field(default_factory=set)

    async def list_sites(
        self, customer_id: int | None, search: str | None, limit: int, offset: int
    ) -> tuple[list[Site], int]:
        sites = sorted(self.sites.values(), key=lambda site: (site.name.casefold(), site.id))
        if customer_id is not None:
            sites = [site for site in sites if site.customer_id == customer_id]
        if search:
            term = search.casefold()
            sites = [site for site in sites if term in f"{site.name} {site.address}".casefold()]
        return sites[offset : offset + limit], len(sites)

    async def get_site(self, site_id: int, field_staff_id: int | None) -> Site | None:
        site = self.sites.get(site_id)
        if site is None:
            return None
        if field_staff_id is not None and field_staff_id not in self.job_assignees.get(
            site_id, set()
        ):
            return None
        return site

    async def create_site(
        self, customer_id: int, name: str, address: str, latitude: float, longitude: float
    ) -> Site | None:
        if customer_id not in self.customers:
            return None
        site_id = max(self.sites, default=0) + 1
        site = Site(
            id=site_id,
            customer_id=customer_id,
            name=name,
            address=address,
            latitude=latitude,
            longitude=longitude,
        )
        self.sites[site_id] = site
        return site

    async def update_site(
        self,
        site_id: int,
        customer_id: int,
        name: str,
        address: str,
        latitude: float,
        longitude: float,
    ) -> Site | None:
        if site_id not in self.sites or customer_id not in self.customers:
            return None
        site = Site(
            id=site_id,
            customer_id=customer_id,
            name=name,
            address=address,
            latitude=latitude,
            longitude=longitude,
        )
        self.sites[site_id] = site
        return site

    async def delete_site(self, site_id: int) -> bool:
        if site_id not in self.sites:
            return False
        if site_id in self.sites_with_jobs:
            raise InUseError("Site has jobs and cannot be deleted.")
        del self.sites[site_id]
        return True


@pytest.fixture
def api_client() -> Iterator[tuple[AsyncClient, FakeSiteRepository]]:
    repository = FakeSiteRepository()
    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=1, full_name="Planner Example", email="planner@example.test", role=Role.PLANNER
    )
    app.dependency_overrides[get_site_service] = lambda: SiteService(repository)
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    yield client, repository
    app.dependency_overrides.clear()


async def test_planner_can_filter_and_page_sites(
    api_client: tuple[AsyncClient, FakeSiteRepository],
) -> None:
    client, _ = api_client
    async with client:
        response = await client.get("/api/sites?customerId=1&search=depot&page=2&pageSize=1")

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": 2,
                "customerId": 1,
                "name": "Beta Depot",
                "address": "2 Main Road",
                "latitude": 31.6,
                "longitude": 74.4,
            }
        ],
        "page": 2,
        "pageSize": 1,
        "totalCount": 2,
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("latitude", -90.01),
        ("latitude", 90.01),
        ("longitude", -180.01),
        ("longitude", 180.01),
    ],
)
async def test_create_rejects_coordinates_outside_valid_ranges(
    api_client: tuple[AsyncClient, FakeSiteRepository], field: str, value: float
) -> None:
    client, _ = api_client
    body = {
        "customerId": 1,
        "name": "New Site",
        "address": "4 Main Road",
        "latitude": 31.5,
        "longitude": 74.3,
    }
    body[field] = value
    async with client:
        response = await client.post("/api/sites", json=body)

    assert response.status_code == 400
    assert field in response.json()["errors"]


async def test_site_can_be_created_and_updated(
    api_client: tuple[AsyncClient, FakeSiteRepository],
) -> None:
    client, repository = api_client
    body = {
        "customerId": 2,
        "name": "  New Site  ",
        "address": "  New Address  ",
        "latitude": -90,
        "longitude": 180,
    }
    async with client:
        created = await client.post("/api/sites", json=body)
        body.update({"customerId": 1, "name": "Updated Site"})
        updated = await client.put("/api/sites/4", json=body)

    assert created.status_code == 201
    assert created.json()["name"] == "New Site"
    assert created.json()["address"] == "New Address"
    assert updated.status_code == 200
    assert updated.json()["customerId"] == 1
    assert updated.json()["name"] == "Updated Site"
    assert repository.sites[4].customer_id == 1


async def test_field_staff_can_only_read_a_site_on_their_job(
    api_client: tuple[AsyncClient, FakeSiteRepository],
) -> None:
    client, repository = api_client
    repository.job_assignees[1] = {7}
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=7, full_name="Field Worker", email="field@example.test", role=Role.FIELD_STAFF
    )
    async with client:
        own_site = await client.get("/api/sites/1")
        another_site = await client.get("/api/sites/2")
        site_list = await client.get("/api/sites")

    assert own_site.status_code == 200
    assert another_site.status_code == 404
    assert site_list.status_code == 403


async def test_site_with_jobs_cannot_be_deleted(
    api_client: tuple[AsyncClient, FakeSiteRepository],
) -> None:
    client, repository = api_client
    repository.sites_with_jobs.add(1)
    async with client:
        response = await client.delete("/api/sites/1")

    assert response.status_code == 409
    assert response.json()["code"] == "IN_USE"
    assert 1 in repository.sites


async def test_unused_site_can_be_deleted(
    api_client: tuple[AsyncClient, FakeSiteRepository],
) -> None:
    client, repository = api_client
    async with client:
        response = await client.delete("/api/sites/2")

    assert response.status_code == 204
    assert 2 not in repository.sites
