import numpy as np
import pytest

from src.audio.exceptions import InvalidAudioBlock
from src.audio.sources.browser import MAX_BLOCK_BYTES, BrowserAudioSource


def _pcm(*samples: int) -> bytes:
    return np.array(samples, dtype="<i2").tobytes()


def test_pushed_blocks_are_read_as_float32() -> None:
    source = BrowserAudioSource()
    source.start()

    source.push(_pcm(0, 16_384, -32_768))

    block = source.read(timeout=0)
    assert block.dtype == np.float32
    assert np.allclose(block, [0.0, 0.5, -1.0])


def test_blocks_are_discarded_while_stopped() -> None:
    source = BrowserAudioSource()

    source.push(_pcm(1, 2))  # antes de start()

    assert source.read(timeout=0) is None


def test_queued_audio_survives_stop() -> None:
    source = BrowserAudioSource()
    source.start()
    source.push(_pcm(1, 2))

    source.stop()
    source.push(_pcm(3, 4))

    assert source.read(timeout=0) is not None
    assert source.read(timeout=0) is None


def test_read_returns_none_when_nothing_arrives() -> None:
    source = BrowserAudioSource()
    source.start()

    assert source.read(timeout=0.01) is None


@pytest.mark.parametrize(
    "data",
    [b"", b"\x00", bytes(MAX_BLOCK_BYTES + 2)],
    ids=["vacío", "bytes impares", "demasiado grande"],
)
def test_invalid_blocks_are_rejected(data: bytes) -> None:
    source = BrowserAudioSource()
    source.start()

    with pytest.raises(InvalidAudioBlock):
        source.push(data)
