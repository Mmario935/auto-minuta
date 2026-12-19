import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import api_router
from src.audio.config import audio_settings
from src.audio.constants import AudioCaptureMode
from src.config import settings
from src.constants import Environment
from src.database import SessionFactory, engine
from src.exceptions import register_exception_handlers
from src.transcriptions.config import transcription_settings
from src.transcriptions.constants import TranscriptionMechanism
from src.transcriptions.pipelines import PipelineFactory, resolve_mechanism
from src.transcriptions.pipelines.alignatt import AlignAttConfig, AlignAttPipeline
from src.transcriptions.pipelines.window import WindowConfig, WindowPipeline
from src.transcriptions.service import TranscriptionService
from src.transcriptions.storage import TranscriptionStore
from src.whisper.client import TranscriberInfo, resolve_device
from src.whisper.config import whisper_settings
from src.whisper.faster import FasterWhisperClient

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


def load_engine() -> tuple[TranscriberInfo, PipelineFactory]:
    """Elige el mecanismo y carga solo el motor de Whisper que ese mecanismo necesita."""
    device, _ = resolve_device(whisper_settings.DEVICE, whisper_settings.COMPUTE_TYPE)
    mechanism = resolve_mechanism(transcription_settings.MECHANISM, device)
    # Sin STEP_SECONDS, cada mecanismo usa su propio valor por defecto.
    step = {"step_seconds": s} if (s := transcription_settings.STEP_SECONDS) else {}
    logger.info("Mecanismo de transcripción: %s", mechanism)

    if mechanism == TranscriptionMechanism.ALIGNATT:
        from src.whisper.simul import SimulStreamingClient  # importa PyTorch solo si se usa

        config = AlignAttConfig(
            **step,
            pause_seconds=transcription_settings.PAUSE_SECONDS,
            max_line_seconds=transcription_settings.MAX_LINE_SECONDS,
        )
        return SimulStreamingClient(whisper_settings), partial(AlignAttPipeline, config=config)

    window = WindowConfig(
        **step,
        max_seconds=transcription_settings.MAX_WINDOW_SECONDS,
        pause_seconds=transcription_settings.PAUSE_SECONDS,
    )
    return FasterWhisperClient(whisper_settings), partial(WindowPipeline, window=window)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    validate_settings()
    # Cargar el modelo es lento y bloqueante: se hace en un hilo para no congelar el arranque.
    app.state.transcriber, pipeline_factory = await asyncio.to_thread(load_engine)

    service = TranscriptionService(
        store=TranscriptionStore(SessionFactory),
        pipeline_factory=pipeline_factory,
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
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
register_exception_handlers(app)
app.include_router(api_router)
