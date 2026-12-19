import logging
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable

import numpy as np

from src.audio.sources.base import AudioSource
from src.whisper.client import WhisperSegment

logger = logging.getLogger(__name__)

# Callbacks que se llaman desde el hilo del pipeline (no desde el event loop).
OnSegments = Callable[[list[WhisperSegment], float], None]  # texto final y tiempo procesado
OnPartial = Callable[[str], None]  # texto en curso: cada mensaje reemplaza al anterior
OnError = Callable[[Exception], None]

READ_TIMEOUT_SECONDS = 0.2
PAUSE_POLL_SECONDS = 0.1

# Audio que se conserva antes de la voz, para no perder el inicio de la primera palabra.
PRE_ROLL_SECONDS = 0.3


class TranscriptionPipeline(ABC):
    """Lo común a los mecanismos: hilo propio, pausa, detención y lectura del audio.

    Cada mecanismo define qué hacer con el audio acumulado en `self._audio`:
    - `_advance()` se llama cada vez que llega audio nuevo.
    - `_flush()` se llama al pausar y al detener: debe transcribir todo lo pendiente.

    Corre en un hilo dedicado para no bloquear el event loop de FastAPI.
    Los tiempos se entregan relativos al inicio de la grabación, sin contar pausas.
    """

    def __init__(
        self,
        source: AudioSource,
        on_segments: OnSegments,
        on_partial: OnPartial,
        on_error: OnError,
    ) -> None:
        self._source = source
        self._on_segments = on_segments
        self._on_partial = on_partial
        self._on_error = on_error

        self._audio = np.zeros(0, dtype=np.float32)

        self._paused = threading.Event()
        self._stop_requested = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._source.start()
        self._thread = threading.Thread(target=self._run, name="transcription", daemon=True)
        self._thread.start()

    def pause(self) -> None:
        self._paused.set()
        self._source.stop()  # deja de grabar mientras está en pausa

    def resume(self) -> None:
        self._source.start()
        self._paused.clear()

    def stop(self) -> None:
        """Detiene la captura y espera a que se transcriba el audio pendiente."""
        self._stop_requested.set()
        self._source.stop()
        if self._thread is not None:
            self._thread.join()

    @abstractmethod
    def _advance(self) -> None: ...

    @abstractmethod
    def _flush(self) -> None: ...

    def _run(self) -> None:
        try:
            while not self._stop_requested.is_set():
                if self._paused.is_set():
                    # Lo grabado antes de pausar se transcribe de inmediato.
                    self._drain_source()
                    self._flush()
                    self._stop_requested.wait(PAUSE_POLL_SECONDS)
                    continue

                block = self._source.read(timeout=READ_TIMEOUT_SECONDS)
                if block is None:
                    continue
                self._append(block)
                # Lo que llegó mientras Whisper trabajaba se procesa junto, no bloque a bloque.
                self._drain_source()
                self._advance()
            # Al finalizar se transcribe todo lo que quedó en cola, sin perder el final.
            self._drain_source()
            self._flush()
        except Exception as exc:
            logger.exception("Falló el pipeline de transcripción")
            self._on_error(exc)

    def _append(self, *blocks: np.ndarray) -> None:
        self._audio = np.concatenate([self._audio, *blocks])

    def _drain_source(self) -> None:
        blocks = []
        while (block := self._source.read(timeout=0)) is not None:
            blocks.append(block)
        if blocks:
            self._append(*blocks)
