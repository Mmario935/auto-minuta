"""Carga del motor: elige mecanismo, dispositivo y modelo según los ajustes vigentes."""

import gc
import logging
import sys
from dataclasses import dataclass
from functools import partial

from src.transcriptions.config import transcription_settings
from src.transcriptions.constants import TranscriptionMechanism
from src.transcriptions.pipelines import PipelineFactory, resolve_mechanism
from src.transcriptions.pipelines.alignatt import AlignAttConfig, AlignAttPipeline
from src.transcriptions.pipelines.window import WindowConfig, WindowPipeline
from src.whisper.client import TranscriberInfo, resolve_device
from src.whisper.config import WhisperConfig, whisper_settings
from src.whisper.faster import FasterWhisperClient

logger = logging.getLogger(__name__)

GPU_FAILED = (
    "No se pudo usar la tarjeta gráfica, así que se está transcribiendo con el procesador. "
    "Suele deberse a que faltan las librerías de CUDA (vuelve a ejecutar instalar.py) o a que "
    "el modelo no cabe en la memoria de la tarjeta."
)


@dataclass(frozen=True, slots=True)
class Engine:
    transcriber: TranscriberInfo
    pipeline_factory: PipelineFactory
    mechanism: TranscriptionMechanism
    warning: str | None = None


def load_engine() -> Engine:
    """Carga solo el motor de Whisper que el mecanismo necesita. Si la GPU falla, usa la CPU."""
    device, _ = resolve_device(whisper_settings.DEVICE, whisper_settings.COMPUTE_TYPE)
    mechanism = resolve_mechanism(transcription_settings.MECHANISM, device)
    try:
        return _build(mechanism, whisper_settings)
    except (RuntimeError, ValueError) as exc:
        # Los OSError son de descarga o de disco: en la CPU fallarían igual.
        if device != "cuda" or isinstance(exc, OSError):
            raise
        logger.warning("Falló la GPU, se usa la CPU: %s", exc)

    # Fuera del except: mientras se maneja la excepción, el modelo fallido sigue en memoria.
    _release_gpu()
    on_cpu = whisper_settings.model_copy(
        update={"DEVICE": "cpu", "COMPUTE_TYPE": "auto", "MODEL": "auto"}
    )
    return _build(TranscriptionMechanism.WINDOW, on_cpu, warning=GPU_FAILED)


def _release_gpu() -> None:
    """Devuelve la memoria de un modelo que falló a medio cargar."""
    gc.collect()
    if (torch := sys.modules.get("torch")) is not None:  # solo si AlignAtt llegó a importarlo
        torch.cuda.empty_cache()


def _build(
    mechanism: TranscriptionMechanism, whisper: WhisperConfig, warning: str | None = None
) -> Engine:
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
        client = SimulStreamingClient(whisper)
        return Engine(client, partial(AlignAttPipeline, config=config), mechanism, warning)

    window = WindowConfig(
        **step,
        max_seconds=transcription_settings.MAX_WINDOW_SECONDS,
        pause_seconds=transcription_settings.PAUSE_SECONDS,
    )
    client = FasterWhisperClient(whisper)
    return Engine(client, partial(WindowPipeline, window=window), mechanism, warning)
