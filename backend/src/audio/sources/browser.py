import queue
import threading

import numpy as np

from src.audio.exceptions import InvalidAudioBlock
from src.audio.sources.base import AudioSource

# Un bloque del navegador: PCM int16 mono a 16 kHz. Más de 1 s por mensaje no es un uso normal.
MAX_BLOCK_BYTES = 32_000


class BrowserAudioSource(AudioSource):
    """Audio que captura el navegador y llega por WebSocket.

    No abre dispositivos: el WebSocket entrega cada bloque con push() y el pipeline lo lee con
    read(). Mientras está detenida (pausa o fin) descarta lo que llegue.
    """

    def __init__(self) -> None:
        self._blocks: queue.Queue[np.ndarray] = queue.Queue()
        self._accepting = threading.Event()

    def start(self) -> None:
        self._accepting.set()

    def read(self, timeout: float) -> np.ndarray | None:
        try:
            return self._blocks.get(timeout=timeout) if timeout > 0 else self._blocks.get_nowait()
        except queue.Empty:
            return None

    def stop(self) -> None:
        # Lo ya recibido queda en cola: read() lo sigue entregando hasta vaciarla.
        self._accepting.clear()

    def push(self, data: bytes) -> None:
        if not data or len(data) % 2 or len(data) > MAX_BLOCK_BYTES:
            raise InvalidAudioBlock()
        if not self._accepting.is_set():
            return
        samples = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32_768
        self._blocks.put(samples)
