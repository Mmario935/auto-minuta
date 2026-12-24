from typing import Annotated

from fastapi import Depends, Request

from src.audio.devices import AudioDevices, list_devices
from src.config import settings
from src.constants import Environment
from src.preferences.exceptions import SettingsNotEditable
from src.transcriptions.engine import Engine


def settings_are_editable() -> bool:
    """Los ajustes son del equipo, no de cada usuario: en un servidor compartido, cualquiera que
    se registrara podría cambiárselos a los demás."""
    return settings.ENVIRONMENT == Environment.LOCAL


async def require_editable() -> None:
    if not settings_are_editable():
        raise SettingsNotEditable()


async def get_engine(request: Request) -> Engine:
    return request.app.state.engine


def get_audio_devices() -> AudioDevices:  # síncrona: FastAPI la corre en otro hilo
    if not settings_are_editable():
        return AudioDevices([], [])
    try:
        return list_devices()
    except Exception:  # sin servidor de audio, el resto de los ajustes debe seguir disponible
        return AudioDevices([], [])


EngineDep = Annotated[Engine, Depends(get_engine)]
AudioDevicesDep = Annotated[AudioDevices, Depends(get_audio_devices)]
