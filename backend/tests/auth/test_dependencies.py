import asyncio

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.auth.dependencies import get_current_user
from src.auth.models import AppUser
from src.auth.schemas import User


async def test_simultaneous_requests_share_one_local_user(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def request() -> User:
        async with session_factory() as db:
            return await get_current_user(db)

    users = await asyncio.gather(*(request() for _ in range(5)))

    assert len({user.id for user in users}) == 1
    assert users[0].username == "local"
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(AppUser)) == 1
