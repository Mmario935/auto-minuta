import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.auth.models import AppUser, AuthCredential
from tests.conftest import CREDENTIALS as ANA

BASE = "/api/v1/auth"


async def test_register_starts_a_protected_session(anonymous_client: AsyncClient) -> None:
    response = await anonymous_client.post(f"{BASE}/register", json=ANA)

    assert response.status_code == 201
    assert response.json().keys() == {"id", "username"}
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("session=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


async def test_password_is_stored_hashed(
    anonymous_client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await anonymous_client.post(f"{BASE}/register", json=ANA)

    async with session_factory() as db:
        password_hash = (await db.scalars(select(AuthCredential.password_hash))).one()
    assert password_hash.startswith("$argon2id$")


async def test_username_is_unique_ignoring_case(anonymous_client: AsyncClient) -> None:
    await anonymous_client.post(f"{BASE}/register", json=ANA)

    response = await anonymous_client.post(f"{BASE}/register", json=ANA | {"username": " Ana "})

    assert response.status_code == 409
    assert response.json()["code"] == "USERNAME_TAKEN"


@pytest.mark.parametrize(
    "invalid",
    [{"username": "an"}, {"username": "ana maría"}, {"password": "corta"}],
    ids=["usuario-corto", "usuario-con-espacios", "contraseña-corta"],
)
async def test_register_validates_input(anonymous_client: AsyncClient, invalid: dict) -> None:
    response = await anonymous_client.post(f"{BASE}/register", json=ANA | invalid)

    assert response.status_code == 422


async def test_login_after_logout(anonymous_client: AsyncClient) -> None:
    registered = await anonymous_client.post(f"{BASE}/register", json=ANA)
    logout = await anonymous_client.post(f"{BASE}/logout")
    assert logout.status_code == 204
    assert "session" not in anonymous_client.cookies

    response = await anonymous_client.post(f"{BASE}/login", json=ANA | {"username": "ANA"})

    assert response.status_code == 200
    assert response.json() == registered.json()
    assert "session" in anonymous_client.cookies


@pytest.mark.parametrize("wrong", [{"username": "beto"}, {"password": "otra-contraseña"}])
async def test_login_does_not_reveal_what_failed(
    anonymous_client: AsyncClient, wrong: dict
) -> None:
    await anonymous_client.post(f"{BASE}/register", json=ANA)
    await anonymous_client.post(f"{BASE}/logout")

    response = await anonymous_client.post(f"{BASE}/login", json=ANA | wrong)

    assert response.status_code == 401
    assert response.json() == {
        "code": "INVALID_CREDENTIALS",
        "message": "Usuario o contraseña incorrectos.",
    }
    assert "session" not in anonymous_client.cookies


async def test_me_returns_the_session_user(client: AsyncClient) -> None:
    response = await client.get(f"{BASE}/me")

    assert response.status_code == 200
    assert response.json()["username"] == "ana"


async def test_session_of_deleted_user_is_rejected(
    client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    async with session_factory.begin() as db:
        await db.execute(delete(AppUser))

    assert (await client.get(f"{BASE}/me")).status_code == 401
