from collections.abc import Iterator
from dataclasses import dataclass, field

import bcrypt
import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_user_repository, get_user_service
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import ACCESS_COOKIE, create_access_token
from app.domain.enums import Role
from app.domain.exceptions import DuplicateEmailError
from app.main import app
from app.repositories.base import AuthUser, CurrentUser, LoginUser, ManagedUser
from app.services.user_service import UserService


@dataclass
class FakeManagedUserRepository:
    users: dict[int, ManagedUser] = field(
        default_factory=lambda: {
            1: ManagedUser(
                id=1,
                full_name="Admin Example",
                email="admin@example.test",
                role=Role.ADMIN,
                is_active=True,
            ),
            2: ManagedUser(
                id=2,
                full_name="Planner Example",
                email="planner@example.test",
                role=Role.PLANNER,
                is_active=True,
            ),
            3: ManagedUser(
                id=3,
                full_name="Field Example",
                email="field@example.test",
                role=Role.FIELD_STAFF,
                is_active=True,
            ),
        }
    )
    token_versions: dict[int, int] = field(default_factory=lambda: {1: 0, 2: 0, 3: 0})
    password_hashes: dict[int, str] = field(default_factory=dict)

    async def get_for_login(self, email: str) -> LoginUser | None:
        return None

    async def get_auth_user(self, user_id: int) -> AuthUser | None:
        user = self.users.get(user_id)
        if user is None:
            return None
        return AuthUser(
            **user.model_dump(),
            token_version=self.token_versions[user_id],
        )

    async def bump_token_version(self, user_id: int) -> None:
        self.token_versions[user_id] += 1

    async def list_users(
        self,
        role: Role | None,
        is_active: bool | None,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ManagedUser], int]:
        users = sorted(self.users.values(), key=lambda user: (user.full_name, user.id))
        if role is not None:
            users = [user for user in users if user.role == role]
        if is_active is not None:
            users = [user for user in users if user.is_active == is_active]
        if search:
            term = search.lower()
            users = [
                user
                for user in users
                if term in user.full_name.lower() or term in user.email.lower()
            ]
        return users[offset : offset + limit], len(users)

    async def get_user(self, user_id: int) -> ManagedUser | None:
        return self.users.get(user_id)

    async def create_user(
        self, full_name: str, email: str, password_hash: str, role: Role
    ) -> ManagedUser:
        if any(user.email == email for user in self.users.values()):
            raise DuplicateEmailError()
        user_id = max(self.users, default=0) + 1
        user = ManagedUser(
            id=user_id,
            full_name=full_name,
            email=email,
            role=role,
            is_active=True,
        )
        self.users[user_id] = user
        self.token_versions[user_id] = 0
        self.password_hashes[user_id] = password_hash
        return user

    async def update_user(
        self,
        user_id: int,
        full_name: str,
        email: str,
        role: Role,
        is_active: bool,
    ) -> ManagedUser | None:
        if user_id not in self.users:
            return None
        if any(user.id != user_id and user.email == email for user in self.users.values()):
            raise DuplicateEmailError()
        current = self.users[user_id]
        self.users[user_id] = ManagedUser(
            id=user_id,
            full_name=full_name,
            email=email,
            role=role,
            is_active=is_active,
        )
        if current.role != role or current.is_active != is_active:
            self.token_versions[user_id] += 1
        return self.users[user_id]

    async def reset_password(self, user_id: int, password_hash: str) -> bool:
        if user_id not in self.users:
            return False
        self.password_hashes[user_id] = password_hash
        self.token_versions[user_id] += 1
        return True


@pytest.fixture
def api_client() -> Iterator[tuple[AsyncClient, FakeManagedUserRepository]]:
    repository = FakeManagedUserRepository()
    admin = CurrentUser(
        id=1, full_name="Admin Example", email="admin@example.test", role=Role.ADMIN
    )
    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_user] = lambda: admin
    app.dependency_overrides[get_user_service] = lambda: UserService(repository)
    limiter.reset()
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    yield client, repository
    app.dependency_overrides.clear()
    limiter.reset()


async def test_non_admin_cannot_read_or_manage_users(
    api_client: tuple[AsyncClient, FakeManagedUserRepository],
) -> None:
    client, _ = api_client
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=3, full_name="Field Example", email="field@example.test", role=Role.FIELD_STAFF
    )

    async with client:
        response = await client.get("/api/users")

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


async def test_cookie_authenticated_user_change_requires_csrf(api_client) -> None:
    client, _ = api_client
    client.cookies.set(ACCESS_COOKIE, "test-token")
    async with client:
        response = await client.post(
            "/api/users",
            json={
                "fullName": "New User",
                "email": "new@example.test",
                "password": "valid-password",
                "role": "Planner",
            },
        )

    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"


async def test_admin_can_filter_and_page_users(
    api_client: tuple[AsyncClient, FakeManagedUserRepository],
) -> None:
    client, _ = api_client
    async with client:
        response = await client.get("/api/users?role=FieldStaff&page=1&pageSize=1")

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": 3,
                "fullName": "Field Example",
                "email": "field@example.test",
                "role": "FieldStaff",
                "isActive": True,
            }
        ],
        "page": 1,
        "pageSize": 1,
        "totalCount": 1,
    }


async def test_duplicate_email_is_a_field_validation_error(
    api_client: tuple[AsyncClient, FakeManagedUserRepository],
) -> None:
    client, _ = api_client
    async with client:
        response = await client.post(
            "/api/users",
            json={
                "fullName": "Duplicate Example",
                "email": "ADMIN@example.test",
                "password": "valid-password",
                "role": "Planner",
            },
        )

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert "email" in response.json()["errors"]


async def test_created_user_password_is_stored_as_a_bcrypt_hash(
    api_client: tuple[AsyncClient, FakeManagedUserRepository],
) -> None:
    client, repository = api_client
    password = "valid-password"
    async with client:
        response = await client.post(
            "/api/users",
            json={
                "fullName": "New Field User",
                "email": "new.field@example.test",
                "password": password,
                "role": "FieldStaff",
            },
        )

    assert response.status_code == 201
    assert response.json()["isActive"] is True
    assert bcrypt.checkpw(password.encode(), repository.password_hashes[4].encode())


async def test_role_change_revokes_existing_tokens(
    api_client: tuple[AsyncClient, FakeManagedUserRepository],
) -> None:
    client, repository = api_client
    async with client:
        response = await client.put(
            "/api/users/3",
            json={
                "fullName": "Field Example",
                "email": "field@example.test",
                "role": "Planner",
                "isActive": True,
            },
        )

    assert response.status_code == 200
    assert repository.token_versions[3] == 1


async def test_deactivation_invalidates_the_users_existing_token(api_client) -> None:
    client, repository = api_client
    token, _ = create_access_token(3, 0, get_settings())
    async with client:
        update = await client.put(
            "/api/users/3",
            json={
                "fullName": "Field Example",
                "email": "field@example.test",
                "role": "FieldStaff",
                "isActive": False,
            },
        )
        app.dependency_overrides.pop(get_current_user)
        app.dependency_overrides[get_user_repository] = lambda: repository
        me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert update.status_code == 200
    assert me.status_code == 401
    assert repository.token_versions[3] == 1


async def test_password_reset_revokes_tokens_and_is_rate_limited(
    api_client: tuple[AsyncClient, FakeManagedUserRepository],
) -> None:
    client, repository = api_client
    async with client:
        responses = [
            await client.post(
                "/api/users/3/reset-password",
                json={"newPassword": "another-password"},
            )
            for _ in range(6)
        ]

    assert [response.status_code for response in responses] == [204] * 5 + [429]
    assert responses[-1].json()["code"] == "RATE_LIMITED"
    assert repository.token_versions[3] == 5
