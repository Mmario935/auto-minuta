from fastapi import status

from src.exceptions import AppError, Conflict


class NotAuthenticated(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "NOT_AUTHENTICATED"
    message = "Inicia sesión para continuar."


class InvalidCredentials(AppError):
    """El mismo mensaje si falla el usuario o la contraseña: no se revela cuál."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "INVALID_CREDENTIALS"
    message = "Usuario o contraseña incorrectos."


class UsernameTaken(Conflict):
    code = "USERNAME_TAKEN"
    message = "Ese nombre de usuario ya está en uso."
