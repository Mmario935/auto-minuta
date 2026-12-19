from typing import Annotated

from fastapi import Depends, WebSocketException, status
from starlette.requests import HTTPConnection

from src.auth.constants import SESSION_COOKIE
from src.auth.exceptions import NotAuthenticated
from src.auth.models import AppUser
from src.auth.schemas import User
from src.auth.utils import read_session_token
from src.database import DbSession


async def get_current_user(connection: HTTPConnection, db: DbSession) -> User:
    """Usuario que hace la petición, según la cookie de sesión. Si no hay sesión válida, 401.

    Al migrar a un proveedor externo solo cambia esta función (validar el JWT de ellos) y todas
    las rutas siguen protegidas.
    """
    user_id = read_session_token(connection.cookies.get(SESSION_COOKIE, ""))
    if user_id is None:
        raise NotAuthenticated()
    # El bloque devuelve la conexión al terminar: un WebSocket puede durar toda la grabación.
    async with db.begin():
        user = await db.get(AppUser, user_id)
    if user is None:  # la sesión sigue vigente, pero el usuario fue eliminado
        raise NotAuthenticated()
    return User(id=user.id, username=user.username)


async def get_current_user_ws(connection: HTTPConnection, db: DbSession) -> User:
    """Igual que get_current_user, pero cierra el WebSocket en vez de responder 401."""
    try:
        return await get_current_user(connection, db)
    except NotAuthenticated as exc:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION) from exc


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentUserWs = Annotated[User, Depends(get_current_user_ws)]
