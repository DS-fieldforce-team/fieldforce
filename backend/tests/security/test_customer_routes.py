from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_customer_service
from app.domain.enums import Role
from app.domain.exceptions import InUseError
from app.main import app
from app.repositories.base import CurrentUser, Customer, CustomerSite
from app.services.customer_service import CustomerService


@dataclass
class FakeCustomerRepository:
    customers: dict[int, Customer] = field(
        default_factory=lambda: {
            1: Customer(
                id=1,
                name="Alpha Services",
                contact_name="Amos Khan",
                phone="0300-1111111",
                email="alpha@example.test",
                sites=[
                    CustomerSite(
                        id=11,
                        name="Alpha Site",
                        address="1 Main Road",
                        latitude=31.5,
                        longitude=74.3,
                    )
                ],
            ),
            2: Customer(
                id=2,
                name="Beta Industries",
                contact_name="Sara Ali",
                phone="0300-2222222",
                email="beta@example.test",
                sites=[],
            ),
        }
    )
    job_customers: set[int] = field(default_factory=set)

    async def list_customers(
        self, search: str | None, limit: int, offset: int
    ) -> tuple[list[Customer], int]:
        customers = sorted(
            self.customers.values(), key=lambda customer: (customer.name, customer.id)
        )
        if search:
            term = search.casefold()
            customers = [
                customer
                for customer in customers
                if term
                in " ".join(
                    (
                        customer.name,
                        customer.contact_name,
                        customer.email,
                        customer.phone,
                    )
                ).casefold()
            ]
        return customers[offset : offset + limit], len(customers)

    async def get_customer(self, customer_id: int) -> Customer | None:
        return self.customers.get(customer_id)

    async def create_customer(
        self, name: str, contact_name: str, phone: str, email: str
    ) -> Customer:
        customer_id = max(self.customers, default=0) + 1
        customer = Customer(
            id=customer_id,
            name=name,
            contact_name=contact_name,
            phone=phone,
            email=email,
            sites=[],
        )
        self.customers[customer_id] = customer
        return customer

    async def update_customer(
        self, customer_id: int, name: str, contact_name: str, phone: str, email: str
    ) -> Customer | None:
        if customer_id not in self.customers:
            return None
        existing = self.customers[customer_id]
        customer = Customer(
            id=customer_id,
            name=name,
            contact_name=contact_name,
            phone=phone,
            email=email,
            sites=existing.sites,
        )
        self.customers[customer_id] = customer
        return customer

    async def delete_customer(self, customer_id: int) -> bool:
        if customer_id not in self.customers:
            return False
        if customer_id in self.job_customers:
            raise InUseError("Customer has sites with jobs and cannot be deleted.")
        del self.customers[customer_id]
        return True


@pytest.fixture
def api_client() -> Iterator[tuple[AsyncClient, FakeCustomerRepository]]:
    repository = FakeCustomerRepository()
    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=1, full_name="Planner Example", email="planner@example.test", role=Role.PLANNER
    )
    app.dependency_overrides[get_customer_service] = lambda: CustomerService(repository)
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    yield client, repository
    app.dependency_overrides.clear()


async def test_planner_can_search_and_page_customers(
    api_client: tuple[AsyncClient, FakeCustomerRepository],
) -> None:
    client, _ = api_client
    async with client:
        response = await client.get("/api/customers?search=alpha&page=1&pageSize=1")

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": 1,
                "name": "Alpha Services",
                "contactName": "Amos Khan",
                "phone": "0300-1111111",
                "email": "alpha@example.test",
            }
        ],
        "page": 1,
        "pageSize": 1,
        "totalCount": 1,
    }


async def test_field_staff_cannot_read_customers(
    api_client: tuple[AsyncClient, FakeCustomerRepository],
) -> None:
    client, _ = api_client
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=7, full_name="Field Worker", email="field@example.test", role=Role.FIELD_STAFF
    )
    async with client:
        response = await client.get("/api/customers")

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


async def test_customer_detail_includes_its_sites(
    api_client: tuple[AsyncClient, FakeCustomerRepository],
) -> None:
    client, _ = api_client
    async with client:
        response = await client.get("/api/customers/1")

    assert response.status_code == 200
    assert response.json()["sites"] == [
        {
            "id": 11,
            "name": "Alpha Site",
            "address": "1 Main Road",
            "latitude": 31.5,
            "longitude": 74.3,
        }
    ]


async def test_customer_can_be_created_and_updated(
    api_client: tuple[AsyncClient, FakeCustomerRepository],
) -> None:
    client, repository = api_client
    body = {
        "name": "New Customer",
        "contactName": "New Contact",
        "phone": "0300-3333333",
        "email": "new@example.test",
    }
    async with client:
        created = await client.post("/api/customers", json=body)
        body["name"] = "Updated Customer"
        updated = await client.put("/api/customers/3", json=body)

    assert created.status_code == 201
    assert created.json()["name"] == "New Customer"
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Customer"
    assert repository.customers[3].name == "Updated Customer"


async def test_customer_with_jobs_cannot_be_deleted(
    api_client: tuple[AsyncClient, FakeCustomerRepository],
) -> None:
    client, repository = api_client
    repository.job_customers.add(1)
    async with client:
        response = await client.delete("/api/customers/1")

    assert response.status_code == 409
    assert response.json()["code"] == "IN_USE"
    assert 1 in repository.customers


async def test_unused_customer_can_be_deleted(
    api_client: tuple[AsyncClient, FakeCustomerRepository],
) -> None:
    client, repository = api_client
    async with client:
        response = await client.delete("/api/customers/2")

    assert response.status_code == 204
    assert 2 not in repository.customers
