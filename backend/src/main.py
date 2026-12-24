import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import api_router
from src.audio.config import audio_settings
from src.audio.constants import AudioCaptureMode
from src.config import settings
from src.constants import Environment
from src.database import SessionFactory, engine
from src.exceptions import register_exception_handlers
from src.preferences.service import load_saved_settings
from src.transcriptions.engine import load_engine
from src.transcriptions.service import TranscriptionService
from src.transcriptions.storage import TranscriptionStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def validate_settings() -> None:
    """Combinaciones de configuración que no tienen sentido y deben impedir el arranque."""
    if (
        settings.ENVIRONMENT == Environment.PRODUCTION
        and audio_settings.CAPTURE_MODE == AudioCaptureMode.LOCAL
    ):
        raise RuntimeError(
            "AUDIO_CAPTURE_MODE=local no está permitido en producción: un servidor no debe "
            "grabar su propio audio. Usa AUDIO_CAPTURE_MODE=browser."
        )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    load_saved_settings()
    validate_settings()
    # Cargar el modelo es lento y bloqueante: se hace en un hilo para no congelar el arranque.
    app.state.engine = await asyncio.to_thread(load_engine)

    service = TranscriptionService(
        store=TranscriptionStore(SessionFactory),
        pipeline_factory=app.state.engine.pipeline_factory,
    )
    await service.recover_interrupted()
    app.state.transcription_service = service

    yield

    await service.shutdown()  # si se apaga el servidor grabando, se guarda lo transcrito
    await engine.dispose()


app_configs: dict = {"title": settings.APP_NAME, "version": settings.APP_VERSION}
if not settings.ENVIRONMENT.shows_docs:
    app_configs["openapi_url"] = None  # desactiva /docs y /redoc

app = FastAPI(lifespan=lifespan, **app_configs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)
register_exception_handlers(app)
app.include_router(api_router)
