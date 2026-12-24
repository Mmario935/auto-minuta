from fastapi import status

from src.exceptions import AppError


class SettingsNotEditable(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "SETTINGS_NOT_EDITABLE"
    message = "En este servidor los ajustes los define quien lo administra."


class EngineLoadFailed(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "ENGINE_LOAD_FAILED"
    message = (
        "No se pudo cargar el modelo con esos ajustes, así que se mantuvieron los anteriores. "
        "Si es la primera vez que usas ese modelo, revisa tu conexión a internet."
    )
