"""Lo común a los dos motores de Whisper: tipos, protocolos y utilidades."""

import re
from dataclasses import dataclass
from typing import Protocol

import ctranslate2
import numpy as np

from src.whisper.cuda import detect_gpu

SAMPLE_RATE = 16_000

# Memoria total de la GPU (en MB) desde la que se usa cada modelo. nvidia-smi informa algo menos
# que lo que anuncia el fabricante: una GPU de "4 GB" puede aparecer con 3.9xx.
TURBO_MIN_MEMORY_MB = 3_800
SMALL_MIN_MEMORY_MB = 1_900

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


def resolve_model(model: str, device: str, memory_factor: float = 1.0) -> str:
    """Con "auto", el modelo más preciso que el equipo puede transcribir en tiempo real.

    `memory_factor`: cuánta más memoria de GPU necesita el motor respecto de faster-whisper.
    """
    if model != "auto":
        return model
    gpu = detect_gpu() if device == "cuda" else None
    if gpu is None:
        return "base"
    if gpu.memory_mb >= TURBO_MIN_MEMORY_MB * memory_factor:
        return "turbo"
    return "small" if gpu.memory_mb >= SMALL_MIN_MEMORY_MB * memory_factor else "base"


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

    def close(self) -> None:
        """Libera la memoria del modelo. Después de esto no se puede volver a usar."""
        ...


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
