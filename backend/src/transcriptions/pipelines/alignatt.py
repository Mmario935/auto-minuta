"""Mecanismo AlignAtt: cada palabra se escribe una sola vez. Pensado para GPU: en una CPU
modesta procesa más lento que el tiempo real y se va atrasando (sin perder audio)."""

import logging
import re
from dataclasses import dataclass

import numpy as np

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
from src.whisper.client import (
    StreamingSession,
    StreamingTranscriber,
    WhisperSegment,
    WhisperWord,
    clean_text,
)

logger = logging.getLogger(__name__)

_SENTENCE_END = re.compile(r"[.?!]\s*$")
# El punto que cierra una frase a veces llega pegado a la primera palabra de la siguiente.
_LEADING_PUNCTUATION = re.compile(r"^[\s.,;:!?]+")


@dataclass(frozen=True, slots=True)
class AlignAttConfig:
    step_seconds: float = 1.0  # cada cuánto se le entrega audio nuevo a Whisper
    pause_seconds: float = 0.5  # pausa que escribe la última palabra pendiente...
    min_line_seconds: float = 5.0  # ...y cierra la línea si ya es al menos así de larga
    long_pause_seconds: float = 1.5  # pausa que cierra la línea aunque sea corta
    max_line_seconds: float = 20.0  # sin pausas, la línea se cierra en el próximo punto
    reset_silence_seconds: float = 5.0  # tras este silencio Whisper empieza de cero


class AlignAttPipeline(TranscriptionPipeline):
    """Entrega el audio a Whisper (SimulStreaming) y publica solo las palabras nuevas.

    - Cada `step_seconds` el audio nuevo se le entrega a Whisper. Nada de lo escrito se vuelve
      a transcribir ni cambia.
    - Las palabras forman la línea en curso (se publica completa en cada cambio, solo crece).
      La línea se cierra en una pausa o, si nadie hace pausas, en el próximo punto.
    - Los tramos sin voz no se le entregan a Whisper, que en silencio inventa texto. Si el
      silencio es corto, se le entrega como ceros para que el contexto siga continuo.
    """

    def __init__(
        self,
        source: AudioSource,
        transcriber: StreamingTranscriber,
        config: AlignAttConfig,
        on_segments: OnSegments,
        on_partial: OnPartial,
        on_error: OnError,
        speech_detector: SpeechDetector = detect_speech,
    ) -> None:
        super().__init__(source, on_segments, on_partial, on_error)
        self._transcriber = transcriber
        self._config = config
        self._detect_speech = speech_detector

        self._step_frames = int(config.step_seconds * SAMPLE_RATE)
        self._pre_roll_frames = int(PRE_ROLL_SECONDS * SAMPLE_RATE)

        self._processed_seconds = 0.0  # tiempo de grabación ya procesado (incluye silencios)
        self._session: StreamingSession | None = None
        self._session_origin = 0.0  # tiempo de grabación en que empezó la sesión de Whisper
        self._in_speech = False
        self._silence_seconds = 0.0  # audio sin voz desde lo último entregado a Whisper
        self._silence_tail = np.zeros(0, dtype=np.float32)  # final del último tramo sin voz
        self._line: list[WhisperWord] = []  # tiempos ya relativos a la grabación

    def _advance(self) -> None:
        # Aunque Whisper vaya atrasado, el audio se entrega siempre en trozos de un paso: con
        # trozos grandes SimulStreaming descarta palabras. Si se atrasa, crece la espera, pero
        # no se pierde nada.
        while len(self._audio) >= self._step_frames:
            chunk = self._audio[: self._step_frames]
            self._audio = self._audio[len(chunk) :]
            self._process_chunk(chunk)

    def _flush(self) -> None:
        """Procesa todo lo pendiente, escribe la última palabra y cierra la línea."""
        self._advance()
        if len(self._audio):  # el resto, más corto que un paso
            chunk, self._audio = self._audio, np.zeros(0, dtype=np.float32)
            self._process_chunk(chunk)
        if self._in_speech:
            self._end_speech(close_line=True)
        self._close_line()

    def _process_chunk(self, chunk: np.ndarray) -> None:
        duration = len(chunk) / SAMPLE_RATE
        speech = self._detect_speech(chunk, self._config.pause_seconds)
        if not speech:
            if self._in_speech:
                self._end_speech()
            self._add_silence(chunk)
            self._processed_seconds += duration
            if self._silence_seconds >= self._config.long_pause_seconds:
                self._close_line()
            return

        speech_start, speech_end = speech[0][0], speech[-1][1]
        start = 0
        if not self._in_speech:
            start = max(0, speech_start - self._pre_roll_frames)
            self._add_silence(chunk[:start])
            missing_pre_roll = self._pre_roll_frames - (speech_start - start)
            self._resume_speech(
                at_seconds=self._processed_seconds + start / SAMPLE_RATE,
                pre_roll=self._silence_tail[len(self._silence_tail) - missing_pre_roll :]
                if missing_pre_roll > 0
                else np.zeros(0, dtype=np.float32),
            )

        if len(chunk) - speech_end >= self._config.pause_seconds * SAMPLE_RATE:
            # La frase terminó dentro de este trozo: se escribe completa.
            cut = min(len(chunk), speech_end + self._pre_roll_frames)
            self._session.insert_audio(chunk[start:cut])
            self._end_speech()
            self._add_silence(chunk[cut:])
        else:
            self._session.insert_audio(chunk[start:])
            self._publish(self._session.process())
        self._processed_seconds += duration

    def _add_silence(self, audio: np.ndarray) -> None:
        self._silence_seconds += len(audio) / SAMPLE_RATE
        self._silence_tail = np.concatenate([self._silence_tail, audio])[-self._pre_roll_frames :]

    def _resume_speech(self, at_seconds: float, pre_roll: np.ndarray) -> None:
        """Vuelve a entregar audio a Whisper. `pre_roll` es el final del silencio anterior:
        ahí puede empezar la primera palabra."""
        self._silence_seconds -= len(pre_roll) / SAMPLE_RATE
        resumes_at = at_seconds - len(pre_roll) / SAMPLE_RATE

        if self._session is None or self._silence_seconds >= self._config.reset_silence_seconds:
            self._session = self._transcriber.new_session()
            self._session_origin = resumes_at
        elif self._silence_seconds > 0:
            # Silencio corto: se entrega como ceros para que los tiempos sigan continuos.
            self._session.insert_audio(
                np.zeros(int(self._silence_seconds * SAMPLE_RATE), dtype=np.float32)
            )
        if len(pre_roll):
            self._session.insert_audio(pre_roll)
        self._silence_seconds = 0.0
        self._silence_tail = np.zeros(0, dtype=np.float32)
        self._in_speech = True

    def _end_speech(self, close_line: bool = False) -> None:
        self._publish(self._session.process(final=True))
        self._in_speech = False
        if close_line or self._line_seconds() >= self._config.min_line_seconds:
            self._close_line()

    def _publish(self, words: list[WhisperWord]) -> None:
        if not words:
            return
        offset = self._session_origin
        self._line += [
            WhisperWord(w.start_seconds + offset, w.end_seconds + offset, w.text) for w in words
        ]
        self._on_partial(self._line_text())

        seconds = self._line_seconds()
        if seconds >= 2 * self._config.max_line_seconds or (
            seconds >= self._config.max_line_seconds and _SENTENCE_END.search(self._line[-1].text)
        ):
            self._close_line()

    def _line_text(self) -> str:
        return _LEADING_PUNCTUATION.sub("", clean_text("".join(word.text for word in self._line)))

    def _line_seconds(self) -> float:
        return self._line[-1].end_seconds - self._line[0].start_seconds if self._line else 0.0

    def _close_line(self) -> None:
        segments = []
        if self._line and (text := self._line_text()):
            segments.append(
                WhisperSegment(self._line[0].start_seconds, self._line[-1].end_seconds, text)
            )
        self._line = []
        # El tiempo de la grabación avanza aunque no haya texto.
        self._on_segments(segments, self._processed_seconds)
