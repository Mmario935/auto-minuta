from types import SimpleNamespace

import numpy as np

from src.whisper import simul
from src.whisper.client import WhisperWord


class _FakeProcessor:
    def __init__(self) -> None:
        self.chunks: list[tuple[int, float]] = []

    def insert_audio_chunk(self, audio: np.ndarray, end_time: float) -> None:
        self.chunks.append((len(audio), end_time))

    def process_iter(self, is_last: bool = False):
        tokens = [
            SimpleNamespace(start=0.0, end=0.4, text=" Hola"),
            SimpleNamespace(start=0.4, end=0.5, text=" "),
        ]
        return tokens, 1.0


def _session() -> tuple[simul.SimulStreamingSession, _FakeProcessor]:
    session = simul.SimulStreamingSession.__new__(simul.SimulStreamingSession)  # sin modelo
    processor = _FakeProcessor()
    session._processor, session._inserted_seconds = processor, 0.0
    return session, processor


def test_session_tells_whisper_where_the_audio_ends() -> None:
    session, processor = _session()
    session.insert_audio(np.zeros(16_000, dtype=np.float32))
    session.insert_audio(np.zeros(8_000, dtype=np.float32))

    assert processor.chunks == [(16_000, 1.0), (8_000, 1.5)]


def test_session_returns_only_real_words() -> None:
    session, _ = _session()

    assert session.process() == [WhisperWord(0.0, 0.4, " Hola")]
