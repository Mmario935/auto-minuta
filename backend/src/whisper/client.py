import logging
import os
import re
from dataclasses import dataclass
from typing import Protocol

import ctranslate2
import numpy as np
from faster_whisper import WhisperModel

from src.whisper.config import WhisperConfig

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
LOW_CONFIDENCE_LOGPROB = -1.0  # el mismo umbral que usa Whisper

# Whisper escribe "..." cuando un bloque corta una frase; en una transcripción continua sobran.
_ELLIPSIS = re.compile(r"\s*(?:\.{3}|…)\s*")
_SPACES = re.compile(r"\s{2,}")


def clean_text(text: str) -> str:
    return _SPACES.sub(" ", _ELLIPSIS.sub(" ", text)).strip()


@dataclass(frozen=True, slots=True)
class WhisperSegment:
    start_seconds: float
    end_seconds: float
    text: str


class Transcriber(Protocol):
    """Lo que la app necesita de un motor de transcripción (permite usar fakes en tests)."""

    model_name: str
    device: str
    language: str

    def transcribe(
        self, audio: np.ndarray, initial_prompt: str | None = None
    ) -> list[WhisperSegment]: ...


def resolve_device(device: str, compute_type: str) -> tuple[str, str]:
    """Elige CUDA si hay una GPU NVIDIA disponible; si no, CPU. Ajusta el tipo de cómputo."""
    if device == "auto":
        device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
    if compute_type == "auto":
        compute_type = "float16" if device == "cuda" else "int8"
    return device, compute_type


class WhisperClient:
    def __init__(self, config: WhisperConfig) -> None:
        self.model_name = config.MODEL
        self.language = config.LANGUAGE
        self.beam_size = config.BEAM_SIZE
        self.no_speech_threshold = config.NO_SPEECH_THRESHOLD
        self.device, self.compute_type = resolve_device(config.DEVICE, config.COMPUTE_TYPE)
        self.cpu_threads = config.CPU_THREADS or os.cpu_count() or 4

        logger.info(
            "Cargando Whisper '%s' en %s (%s, %d hilos)...",
            self.model_name,
            self.device,
            self.compute_type,
            self.cpu_threads,
        )
        self._model = self._load_model()
        logger.info("Whisper listo.")

    def _load_model(self) -> WhisperModel:
        options = {
            "device": self.device,
            "compute_type": self.compute_type,
            "cpu_threads": self.cpu_threads,
        }
        # Primero se intenta la copia local, para no consultar Hugging Face en cada arranque.
        try:
            return WhisperModel(self.model_name, local_files_only=True, **options)
        except Exception:
            logger.info("Modelo no encontrado en caché: descargando '%s'...", self.model_name)
            return WhisperModel(self.model_name, **options)

    def transcribe(
        self, audio: np.ndarray, initial_prompt: str | None = None
    ) -> list[WhisperSegment]:
        """Transcribe audio PCM float32 mono a 16 kHz. Los tiempos son relativos al bloque."""
        segments, _ = self._model.transcribe(
            audio.astype(np.float32, copy=False),
            language=self.language,
            beam_size=self.beam_size,
            vad_filter=True,
            initial_prompt=initial_prompt,
            condition_on_previous_text=False,
        )
        result: list[WhisperSegment] = []
        for segment in segments:  # es un generador: la transcripción ocurre al iterar
            text = clean_text(segment.text)
            # Con música de fondo no_speech_prob sube aunque el texto sea correcto: solo se
            # descarta si además Whisper desconfía de lo que escribió.
            is_noise = (
                segment.no_speech_prob > self.no_speech_threshold
                and segment.avg_logprob < LOW_CONFIDENCE_LOGPROB
            )
            if not text or is_noise:
                continue
            result.append(WhisperSegment(segment.start, segment.end, text))
        return result
