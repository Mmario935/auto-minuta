"""Mecanismos de transcripción en vivo. Todos publican los mismos mensajes, así que el resto
de la app (servicio, WebSocket, frontend) no sabe cuál está corriendo."""

from collections.abc import Callable

from src.transcriptions.pipelines.base import TranscriptionPipeline

# Crea el pipeline de una grabación. Recibe: source, transcriber, on_segments, on_partial,
# on_error y speech_detector (por nombre).
PipelineFactory = Callable[..., TranscriptionPipeline]
