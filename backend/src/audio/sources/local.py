import logging
import queue
import threading
import warnings

import numpy as np
import soundcard as sc

from src.audio.config import AudioConfig
from src.audio.constants import SAMPLE_RATE
from src.audio.exceptions import AudioCaptureError, AudioDeviceNotFound
from src.audio.sources.base import AudioSource
from src.audio.utils import mix, to_mono

logger = logging.getLogger(__name__)

# En Windows, soundcard avisa con un warning cada vez que hay una discontinuidad en el loopback.
# Esa clase no existe en sus versiones para Linux (PulseAudio/PipeWire) y macOS.
if hasattr(sc, "SoundcardRuntimeWarning"):
    warnings.filterwarnings("ignore", category=sc.SoundcardRuntimeWarning)

# Si el loopback se adelanta al micrófono más de esto (en bloques), se descarta lo más antiguo.
# Se compara contra la cola del micrófono: ambas crecen juntas mientras Whisper está ocupado.
MAX_LOOPBACK_LEAD = 4


def _next_block(blocks: queue.Queue[np.ndarray], timeout: float) -> np.ndarray | None:
    try:
        return blocks.get(timeout=timeout) if timeout > 0 else blocks.get_nowait()
    except queue.Empty:
        return None


class LocalAudioSource(AudioSource):
    """Graba en este PC el audio del sistema (loopback) y, si está activado, el micrófono.

    Solo con el sistema, sus bloques se entregan tal cual: soundcard rellena con ceros cuando
    nada suena, así que el ritmo se mantiene. Con micrófono se mezclan ambos y él marca el
    ritmo: si en ese momento no hay bloque del sistema, se usa silencio.
    """

    def __init__(self, config: AudioConfig) -> None:
        self._config = config
        self._block_frames = int(SAMPLE_RATE * config.BLOCK_SECONDS)
        self._mic_queue: queue.Queue[np.ndarray] = queue.Queue()
        self._loopback_queue: queue.Queue[np.ndarray] = queue.Queue()
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._error: Exception | None = None

    def start(self) -> None:
        loopback, microphone = self._resolve_devices()
        logger.info(
            "Capturando sistema: '%s' | micrófono: '%s'",
            loopback.name,
            microphone.name if microphone else "apagado",
        )

        self._stop_event.clear()
        self._error = None
        self._threads = [
            threading.Thread(
                target=self._record,
                args=(loopback, self._loopback_queue),
                name="loopback",
                daemon=True,
            )
        ]
        if microphone is not None:
            self._threads.append(
                threading.Thread(
                    target=self._record, args=(microphone, self._mic_queue), name="mic", daemon=True
                )
            )
        for thread in self._threads:
            thread.start()

    def read(self, timeout: float) -> np.ndarray | None:
        if self._error is not None:
            raise AudioCaptureError() from self._error
        if not self._config.CAPTURE_MICROPHONE:
            return _next_block(self._loopback_queue, timeout)

        mic_block = _next_block(self._mic_queue, timeout)
        if mic_block is None:
            return None
        while self._loopback_queue.qsize() > self._mic_queue.qsize() + MAX_LOOPBACK_LEAD:
            self._loopback_queue.get_nowait()
        loopback_block = _next_block(self._loopback_queue, timeout=0)
        if loopback_block is None:
            loopback_block = np.zeros_like(mic_block)
        return mix(mic_block, loopback_block)

    def stop(self) -> None:
        # Lo ya grabado queda en cola: read() lo sigue entregando hasta vaciarla.
        self._stop_event.set()
        for thread in self._threads:
            thread.join(timeout=2)
        self._threads = []

    def _resolve_devices(self):
        try:
            speaker = (
                sc.get_speaker(self._config.OUTPUT_DEVICE)
                if self._config.OUTPUT_DEVICE
                else sc.default_speaker()
            )
            microphone = None
            if self._config.CAPTURE_MICROPHONE:
                microphone = (
                    sc.get_microphone(self._config.INPUT_DEVICE)
                    if self._config.INPUT_DEVICE
                    else sc.default_microphone()
                )
            loopback = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        except (IndexError, RuntimeError) as exc:
            raise AudioDeviceNotFound() from exc
        return loopback, microphone

    def _record(self, device, target: queue.Queue[np.ndarray]) -> None:
        try:
            # Un búfer de un bloque completo reduce los microcortes cuando la CPU está ocupada.
            with device.recorder(
                samplerate=SAMPLE_RATE, channels=1, blocksize=self._block_frames
            ) as recorder:
                while not self._stop_event.is_set():
                    target.put(to_mono(recorder.record(numframes=self._block_frames)))
        except Exception as exc:
            logger.exception("Falló la grabación de '%s'", device.name)
            self._error = exc
