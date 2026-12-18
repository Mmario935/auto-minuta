"""Mecanismo de la ventana (texto gris). Pensado para CPU: funciona en tiempo real con "base"."""

import logging
from dataclasses import dataclass

from src.audio.constants import SAMPLE_RATE
from src.audio.sources.base import AudioSource
from src.audio.vad import SpeechDetector, detect_speech
from src.transcriptions.pipelines.base import (
    PRE_ROLL_SECONDS,
    OnError,
    OnPartial,
    OnSegments,
    TranscriptionPipeline,
)
from src.whisper.client import Transcriber, WhisperSegment

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class WindowConfig:
    step_seconds: float = 2.0  # cada cuánto se actualiza el texto en vivo
    max_seconds: float = 15.0  # tamaño máximo de la ventana que se vuelve a transcribir
    pause_seconds: float = 0.5  # pausa que cierra una frase...
    min_seconds: float = 5.0  # ...si ya hay al menos esta cantidad de voz
    long_pause_seconds: float = 1.5  # pausa que cierra la frase aunque sea corta


class WindowPipeline(TranscriptionPipeline):
    """Acumula audio en una ventana que crece y la vuelve a transcribir.

    - Cada `step_seconds` se transcribe la ventana completa y se actualiza el texto en vivo.
    - La ventana se cierra en una pausa (o al llegar a `max_seconds`): su texto se guarda tal
      como estaba en pantalla y se empieza una ventana nueva.
    - El contexto lo da el audio de la ventana. No se le pasa a Whisper el texto anterior: al
      medirlo, hacía que se saltara frases completas.
    - Los tramos sin voz se descartan sin pasar por Whisper, que en silencio inventa texto.
    """

    def __init__(
        self,
        source: AudioSource,
        transcriber: Transcriber,
        window: WindowConfig,
        on_segments: OnSegments,
        on_partial: OnPartial,
        on_error: OnError,
        speech_detector: SpeechDetector = detect_speech,
    ) -> None:
        super().__init__(source, on_segments, on_partial, on_error)
        self._transcriber = transcriber
        self._config = window
        self._detect_speech = speech_detector

        self._step_frames = int(window.step_seconds * SAMPLE_RATE)
        self._max_frames = int(window.max_seconds * SAMPLE_RATE)
        self._pre_roll_frames = int(PRE_ROLL_SECONDS * SAMPLE_RATE)

        self._offset_seconds = 0.0
        # Última pasada sobre la ventana actual: cuánto audio cubrió y qué devolvió.
        self._pass_frames = 0
        self._pass_segments: list[WhisperSegment] = []

    def _advance(self) -> None:
        """Decide qué hacer con la ventana actual: descartar, cerrar, actualizar o esperar."""
        self._close_full_windows()

        speech = self._detect_speech(self._audio, self._config.pause_seconds)
        if not speech:
            if len(self._audio) >= self._step_frames:
                self._close(len(self._audio) - self._pre_roll_frames)
            return

        speech_start, speech_end = speech[0][0], speech[-1][1]
        pause = (len(self._audio) - speech_end) / SAMPLE_RATE
        spoken = (speech_end - speech_start) / SAMPLE_RATE
        has_new_speech = speech_end > self._pass_frames
        if pause >= self._config.long_pause_seconds or (
            pause >= self._config.pause_seconds and spoken >= self._config.min_seconds
        ):
            if has_new_speech:
                self._transcribe_window(len(self._audio))
            self._close(max(speech_end, len(self._audio) - self._pre_roll_frames))
        elif has_new_speech and len(self._audio) - self._pass_frames >= self._step_frames:
            self._transcribe_window(len(self._audio))

    def _flush(self) -> None:
        self._close_full_windows()
        speech = self._detect_speech(self._audio, self._config.pause_seconds)
        if speech and speech[-1][1] > self._pass_frames:
            self._transcribe_window(len(self._audio))
        if len(self._audio):
            self._close(len(self._audio))

    def _close_full_windows(self) -> None:
        """Si nadie hace una pausa, la ventana se cierra donde terminó la última pasada."""
        while len(self._audio) > self._max_frames:
            if self._pass_frames < self._max_frames // 2:  # Whisper viene atrasado
                if not self._detect_speech(
                    self._audio[: self._max_frames], self._config.pause_seconds
                ):
                    self._close(self._max_frames)
                    continue
                self._transcribe_window(self._max_frames)
            self._close(self._pass_frames)

    def _transcribe_window(self, frames: int) -> None:
        self._pass_segments = self._transcriber.transcribe(self._audio[:frames])
        self._pass_frames = frames
        self._on_partial(" ".join(segment.text for segment in self._pass_segments))

    def _close(self, frames: int) -> None:
        """Guarda el texto que ya está en pantalla, sin rehacerlo, y empieza otra ventana."""
        offset = self._offset_seconds
        segments = [
            WhisperSegment(s.start_seconds + offset, s.end_seconds + offset, s.text)
            for s in self._pass_segments
        ]
        self._offset_seconds += frames / SAMPLE_RATE
        self._audio = self._audio[frames:]
        self._pass_frames, self._pass_segments = 0, []
        self._on_segments(segments, self._offset_seconds)  # el tiempo avanza aunque no haya texto
