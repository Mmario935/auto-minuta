from datetime import timedelta

from fastapi import APIRouter, Response, status

from src.auth import service
from src.auth.config import auth_settings
from src.auth.constants import SESSION_COOKIE
from src.auth.dependencies import CurrentUser
from src.auth.schemas import Credentials, User
from src.auth.utils import create_session_token
from src.config import settings
from src.constants import Environment
from src.database import DbSession
from src.exceptions import ErrorResponse

router = APIRouter()

UNAUTHORIZED = {status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}}


def _start_session(response: Response, user: User) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id),
        max_age=int(timedelta(days=auth_settings.SESSION_DAYS).total_seconds()),
        httponly=True,  # JavaScript no puede leerla
        samesite="lax",  # otros sitios no pueden usarla para hacer peticiones
        secure=settings.ENVIRONMENT != Environment.LOCAL,  # fuera de este equipo, solo HTTPS
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Crear cuenta",
    description="Crea el usuario y deja la sesión iniciada.",
    responses={status.HTTP_409_CONFLICT: {"model": ErrorResponse}},
)
async def register(credentials: Credentials, response: Response, db: DbSession) -> User:
    user = await service.register(db, credentials)
    _start_session(response, user)
    return user


@router.post("/login", summary="Iniciar sesión", responses=UNAUTHORIZED)
async def login(credentials: Credentials, response: Response, db: DbSession) -> User:
    user = await service.authenticate(db, credentials)
    _start_session(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión")
async def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE)


@router.get("/me", summary="Usuario con la sesión iniciada", responses=UNAUTHORIZED)
async def get_me(user: CurrentUser) -> User:
    return user
