"""Motor de la ventana (texto gris): faster-whisper transcribe cada bloque completo."""

import logging
import os

import numpy as np
from faster_whisper import WhisperModel

from src.whisper.client import WhisperSegment, clean_text, resolve_device, resolve_model
from src.whisper.config import WhisperConfig
from src.whisper.cuda import prepare_cuda_libraries

logger = logging.getLogger(__name__)

LOW_CONFIDENCE_LOGPROB = -1.0  # el mismo umbral que usa Whisper


def vocabulary_hint(vocabulary: str, language: str) -> str | None:
    """Whisper imita el estilo de esta pista: con la lista suelta deja de poner tildes y puntos.
    Dentro de una frase bien escrita los conserva, y además reconoce más palabras."""
    words = vocabulary.strip().rstrip(".,")
    if not words:
        return None
    return f"Transcripción en español. Se mencionan: {words}." if language == "es" else f"{words}."


class FasterWhisperClient:
    def __init__(self, config: WhisperConfig) -> None:
        self.language = config.LANGUAGE
        self.hotwords = vocabulary_hint(config.VOCABULARY, config.LANGUAGE)
        self.beam_size = config.BEAM_SIZE
        self.no_speech_threshold = config.NO_SPEECH_THRESHOLD
        self.device, self.compute_type = resolve_device(config.DEVICE, config.COMPUTE_TYPE)
        self.model_name = resolve_model(config.MODEL, self.device)
        self.cpu_threads = config.CPU_THREADS or os.cpu_count() or 4

        logger.info(
            "Cargando Whisper '%s' en %s (%s, %d hilos)...",
            self.model_name,
            self.device,
            self.compute_type,
            self.cpu_threads,
        )
        if self.device == "cuda":
            prepare_cuda_libraries()
        self._model = self._load_model()
        if self.device == "cuda":
            self._check_gpu()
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

    def _check_gpu(self) -> None:
        """Las librerías de CUDA se cargan recién al transcribir: si faltan, mejor saberlo aquí
        que cuando el usuario ya está grabando."""
        silence = np.zeros(16_000, dtype=np.float32)
        segments, _ = self._model.transcribe(silence, language="es", beam_size=1)
        list(segments)

    def close(self) -> None:
        self._model.model.unload_model()

    def transcribe(self, audio: np.ndarray) -> list[WhisperSegment]:
        """Transcribe audio PCM float32 mono a 16 kHz. Los tiempos son relativos al bloque."""
        segments, _ = self._model.transcribe(
            audio.astype(np.float32, copy=False),
            language=None if self.language == "auto" else self.language,
            beam_size=self.beam_size,
            vad_filter=True,
            condition_on_previous_text=False,
            hotwords=self.hotwords,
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
