import numpy as np

from src.audio.config import AudioConfig
from src.audio.sources.local import LocalAudioSource


def _source_with_queued(
    mic_blocks: int, loopback_blocks: int, microphone: bool = True
) -> LocalAudioSource:
    source = LocalAudioSource(AudioConfig(CAPTURE_MICROPHONE=microphone))
    for _ in range(mic_blocks):
        source._mic_queue.put(np.full(4, 0.1, dtype=np.float32))
    for _ in range(loopback_blocks):
        source._loopback_queue.put(np.full(4, 0.2, dtype=np.float32))
    return source


def test_backlog_while_busy_is_not_dropped() -> None:
    # Mientras Whisper transcribe, ambas colas crecen juntas: no se debe descartar nada.
    source = _source_with_queued(mic_blocks=10, loopback_blocks=10)

    blocks = [source.read(timeout=0) for _ in range(10)]

    assert all(np.allclose(block, 0.3) for block in blocks)


def test_silent_loopback_is_filled_with_zeros() -> None:
    source = _source_with_queued(mic_blocks=2, loopback_blocks=0)

    assert np.allclose(source.read(timeout=0), 0.1)


def test_loopback_far_ahead_drops_oldest() -> None:
    source = _source_with_queued(mic_blocks=1, loopback_blocks=10)

    source.read(timeout=0)

    assert source._loopback_queue.qsize() <= 4


def test_without_microphone_only_system_audio_is_read() -> None:
    source = _source_with_queued(mic_blocks=0, loopback_blocks=10, microphone=False)

    blocks = [source.read(timeout=0) for _ in range(10)]

    assert all(np.allclose(block, 0.2) for block in blocks)  # ninguno descartado
    assert source.read(timeout=0) is None


def test_read_without_data_returns_none() -> None:
    assert _source_with_queued(0, 0).read(timeout=0) is None
