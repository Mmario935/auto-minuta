from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from src.auth.config import auth_settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Lento a propósito (dificulta adivinar contraseñas): llamar siempre desde un hilo."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Igual de lento que hash_password: llamar siempre desde un hilo."""
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_session_token(user_id: UUID) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=auth_settings.SESSION_DAYS),
    }
    return jwt.encode(
        payload, auth_settings.JWT_SECRET.get_secret_value(), algorithm=auth_settings.JWT_ALG
    )


def read_session_token(token: str) -> UUID | None:
    """Devuelve el id del usuario, o None si el token venció o no lo firmamos nosotros."""
    try:
        payload = jwt.decode(
            token,
            auth_settings.JWT_SECRET.get_secret_value(),
            algorithms=[auth_settings.JWT_ALG],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    return UUID(payload["sub"])
