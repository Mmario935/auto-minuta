from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from src.auth.constants import LOCAL_USERNAME
from src.auth.models import AppUser
from src.auth.schemas import User
from src.database import DbSession


async def get_current_user(db: DbSession) -> User:
    """Usuario que hace la petición.

    Mientras no haya login, siempre es el usuario local (se crea la primera vez). Cuando se
    implemente la autenticación, solo cambia esta función (validar el JWT de la cookie) y todas
    las rutas quedan protegidas.
    """
    query = select(AppUser).where(AppUser.username == LOCAL_USERNAME)
    # El bloque devuelve la conexión al terminar: un WebSocket puede durar toda la grabación.
    async with db.begin():
        user = await db.scalar(query)
        if user is None:
            # Dos peticiones simultáneas pueden intentar crearlo: gana una y la otra lo lee.
            await db.execute(
                insert(AppUser).values(username=LOCAL_USERNAME).on_conflict_do_nothing()
            )
            user = (await db.scalars(query)).one()
    return User(id=user.id, username=user.username)


CurrentUser = Annotated[User, Depends(get_current_user)]
