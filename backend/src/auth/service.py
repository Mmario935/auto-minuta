"""Login propio, provisional: se elimina al migrar a un proveedor externo (Auth0, Cognito)."""

import asyncio

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.exceptions import InvalidCredentials, UsernameTaken
from src.auth.models import AppUser, AuthCredential
from src.auth.schemas import Credentials, User
from src.auth.utils import hash_password, verify_password


async def register(db: AsyncSession, credentials: Credentials) -> User:
    password_hash = await asyncio.to_thread(hash_password, credentials.password)
    async with db.begin():  # el usuario y su contraseña se guardan juntos, o ninguno
        user_id = await db.scalar(
            insert(AppUser)
            .values(username=credentials.username)
            .on_conflict_do_nothing(index_elements=[AppUser.username])
            .returning(AppUser.id)
        )
        if user_id is None:
            raise UsernameTaken()
        db.add(AuthCredential(user_id=user_id, password_hash=password_hash))
    return User(id=user_id, username=credentials.username)


async def authenticate(db: AsyncSession, credentials: Credentials) -> User:
    query = (
        select(AppUser.id, AppUser.username, AuthCredential.password_hash)
        .join(AuthCredential, AuthCredential.user_id == AppUser.id)
        .where(AppUser.username == credentials.username)
    )
    async with db.begin():
        row = (await db.execute(query)).one_or_none()
    if row is None or not await asyncio.to_thread(
        verify_password, row.password_hash, credentials.password
    ):
        raise InvalidCredentials()
    return User(id=row.id, username=row.username)
