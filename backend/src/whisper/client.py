"""Lo común a los dos motores de Whisper: tipos, protocolos y utilidades."""

import re
from dataclasses import dataclass
from typing import Protocol

import ctranslate2
import numpy as np

SAMPLE_RATE = 16_000

# Whisper escribe "..." cuando un bloque corta una frase; en una transcripción continua sobran.
_ELLIPSIS = re.compile(r"\s*(?:\.{3}|…)\s*")
_SPACES = re.compile(r"\s{2,}")


def clean_text(text: str) -> str:
    return _SPACES.sub(" ", _ELLIPSIS.sub(" ", text)).strip()


def resolve_device(device: str, compute_type: str) -> tuple[str, str]:
    """Elige CUDA si hay una GPU NVIDIA disponible; si no, CPU. Ajusta el tipo de cómputo."""
    if device == "auto":
        device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
    if compute_type == "auto":
        compute_type = "float16" if device == "cuda" else "int8"
    return device, compute_type


@dataclass(frozen=True, slots=True)
class WhisperSegment:
    start_seconds: float
    end_seconds: float
    text: str


@dataclass(frozen=True, slots=True)
class WhisperWord:
    """Palabra ya definitiva. Los tiempos son relativos al inicio de la sesión."""

    start_seconds: float
    end_seconds: float
    text: str  # incluye el espacio inicial, tal como lo escribe Whisper


class TranscriberInfo(Protocol):
    """Lo que el resto de la app necesita saber del motor, sea cual sea."""

    model_name: str
    device: str
    language: str


class Transcriber(TranscriberInfo, Protocol):
    """Motor de la ventana (texto gris): transcribe un bloque de audio completo."""

    def transcribe(self, audio: np.ndarray) -> list[WhisperSegment]: ...


class StreamingSession(Protocol):
    """Una transcripción en curso: recibe audio y devuelve solo las palabras nuevas."""

    def insert_audio(self, audio: np.ndarray) -> None: ...

    def process(self, final: bool = False) -> list[WhisperWord]:
        """final=True escribe también la última palabra (al hacer una pausa o terminar)."""
        ...


class StreamingTranscriber(TranscriberInfo, Protocol):
    """Motor de AlignAtt: abre una sesión por grabación."""

    def new_session(self) -> StreamingSession: ...
