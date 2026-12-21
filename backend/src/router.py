from fastapi import APIRouter

from src.audio.config import audio_settings
from src.config import settings
from src.schemas import AppConfigResponse
from src.whisper.dependencies import TranscriberDep

router = APIRouter()


@router.get(
    "/config",
    response_model=AppConfigResponse,
    summary="Configuración pública",
    description="Devuelve lo que el frontend necesita saber (modo de captura, modelo, etc.).",
)
async def get_app_config(transcriber: TranscriberDep) -> dict:
    return {
        "app_version": settings.APP_VERSION,
        "audio_capture_mode": audio_settings.CAPTURE_MODE,
        "audio_capture_microphone": audio_settings.CAPTURE_MICROPHONE,
        "whisper_model": transcriber.model_name,
        "whisper_device": transcriber.device,
    }
