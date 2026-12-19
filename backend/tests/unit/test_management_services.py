from unittest.mock import AsyncMock

import pytest

from app.domain.enums import Role
from app.domain.exceptions import NotFoundError
from app.repositories.base import (
    Customer,
    CustomerRepository,
    ManagedUser,
    Site,
    SiteRepository,
    UserRepository,
)
from app.services.customer_service import CustomerService
from app.services.site_service import SiteService
from app.services.user_service import UserService
from tests.fakes import PLANNER, WORKER

CUSTOMER = Customer(
    id=1,
    name="Nishat Mills",
    contact_name="Ahmed Khan",
    phone="+920000000000",
    email="operations@example.test",
)
SITE = Site(
    id=3,
    customer_id=1,
    name="Main Plant",
    address="1 Main Road",
    latitude=31.47,
    longitude=74.41,
)
USER = ManagedUser(
    id=7,
    full_name="Usman Worker",
    email="usman@fieldforce.test",
    role=Role.FIELD_STAFF,
    is_active=True,
)


async def test_customer_list_passes_page_size_and_offset_to_repository():
    repo = AsyncMock(spec=CustomerRepository)
    repo.list_customers.return_value = ([CUSTOMER], 41)

    result = await CustomerService(repo).list_customers("nishat", 3, 10)

    assert result == ([CUSTOMER], 41)
    repo.list_customers.assert_awaited_once_with("nishat", 10, 20)


@pytest.mark.parametrize("operation", ["get_customer", "update_customer"])
async def test_customer_reads_and_updates_raise_when_missing(operation):
    repo = AsyncMock(spec=CustomerRepository)
    repo.get_customer.return_value = None
    repo.update_customer.return_value = None
    service = CustomerService(repo)

    with pytest.raises(NotFoundError):
        if operation == "get_customer":
            await service.get_customer(404)
        else:
            await service.update_customer(404, "Name", "Contact", "123", "a@example.test")


async def test_customer_delete_raises_when_repository_did_not_delete():
    repo = AsyncMock(spec=CustomerRepository)
    repo.delete_customer.return_value = False

    with pytest.raises(NotFoundError):
        await CustomerService(repo).delete_customer(404)


async def test_site_list_forwards_filters_and_pagination():
    repo = AsyncMock(spec=SiteRepository)
    repo.list_sites.return_value = ([SITE], 13)

    result = await SiteService(repo).list_sites(1, "plant", 2, 5)

    assert result == ([SITE], 13)
    repo.list_sites.assert_awaited_once_with(1, "plant", 5, 5)


async def test_site_lookup_limits_field_staff_to_their_own_jobs():
    repo = AsyncMock(spec=SiteRepository)
    repo.get_site.return_value = SITE
    service = SiteService(repo)

    assert await service.get_site(SITE.id, WORKER) == SITE
    repo.get_site.assert_awaited_once_with(SITE.id, WORKER.id)

    repo.get_site.reset_mock()
    assert await service.get_site(SITE.id, PLANNER) == SITE
    repo.get_site.assert_awaited_once_with(SITE.id, None)


async def test_site_create_raises_when_customer_does_not_exist():
    repo = AsyncMock(spec=SiteRepository)
    repo.create_site.return_value = None

    with pytest.raises(NotFoundError):
        await SiteService(repo).create_site(404, "Main Plant", "1 Main Road", 31.47, 74.41)


async def test_site_lookup_raises_when_not_visible_or_missing():
    repo = AsyncMock(spec=SiteRepository)
    repo.get_site.return_value = None

    with pytest.raises(NotFoundError):
        await SiteService(repo).get_site(SITE.id, WORKER)


async def test_user_list_passes_filters_and_page_offset():
    repo = AsyncMock(spec=UserRepository)
    repo.list_users.return_value = ([USER], 21)

    result = await UserService(repo).list_users(Role.FIELD_STAFF, True, "usman", 2, 10)

    assert result == ([USER], 21)
    repo.list_users.assert_awaited_once_with(Role.FIELD_STAFF, True, "usman", 10, 10)


async def test_user_creation_hashes_password_before_repository_write(monkeypatch):
    repo = AsyncMock(spec=UserRepository)
    repo.create_user.return_value = USER

    async def fake_hash_password(password: str) -> str:
        return f"hashed:{password}"

    monkeypatch.setattr("app.services.user_service.hash_password", fake_hash_password)
    result = await UserService(repo).create_user(
        USER.full_name, USER.email, "secret-password", USER.role
    )

    assert result == USER
    repo.create_user.assert_awaited_once_with(
        USER.full_name, USER.email, "hashed:secret-password", USER.role
    )


async def test_user_get_and_update_raise_when_missing():
    repo = AsyncMock(spec=UserRepository)
    repo.get_user.return_value = None
    repo.update_user.return_value = None
    service = UserService(repo)

    with pytest.raises(NotFoundError):
        await service.get_user(404)
    with pytest.raises(NotFoundError):
        await service.update_user(404, "Name", "a@example.test", Role.PLANNER, True)


async def test_password_reset_hashes_password_and_reports_missing_user(monkeypatch):
    repo = AsyncMock(spec=UserRepository)
    repo.reset_password.return_value = False

    async def fake_hash_password(password: str) -> str:
        return f"hashed:{password}"

    monkeypatch.setattr("app.services.user_service.hash_password", fake_hash_password)
    with pytest.raises(NotFoundError):
        await UserService(repo).reset_password(404, "new-password")
    repo.reset_password.assert_awaited_once_with(404, "hashed:new-password")
