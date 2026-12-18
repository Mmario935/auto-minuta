"""Mecanismos de transcripción en vivo. Ambos publican los mismos mensajes, así que el resto
de la app (servicio, WebSocket, frontend) no sabe cuál está corriendo."""

from collections.abc import Callable

from src.transcriptions.constants import TranscriptionMechanism
from src.transcriptions.pipelines.base import TranscriptionPipeline

# Crea el pipeline de una grabación. Recibe: source, transcriber, on_segments, on_partial,
# on_error y speech_detector (por nombre).
PipelineFactory = Callable[..., TranscriptionPipeline]


def resolve_mechanism(mechanism: TranscriptionMechanism, device: str) -> TranscriptionMechanism:
    """Con "auto", AlignAtt solo si hay GPU: en CPU se va atrasando."""
    if mechanism != TranscriptionMechanism.AUTO:
        return mechanism
    if device == "cuda":
        return TranscriptionMechanism.ALIGNATT
    return TranscriptionMechanism.WINDOW
