from types import SimpleNamespace

import numpy as np
import pytest

from src.whisper import client


@pytest.mark.parametrize(
    ("cuda_devices", "device", "compute_type", "expected"),
    [
        (0, "auto", "auto", ("cpu", "int8")),
        (1, "auto", "auto", ("cuda", "float16")),
        (1, "cpu", "auto", ("cpu", "int8")),
        (0, "auto", "float32", ("cpu", "float32")),
    ],
)
def test_resolve_device(monkeypatch, cuda_devices, device, compute_type, expected) -> None:
    monkeypatch.setattr(client.ctranslate2, "get_cuda_device_count", lambda: cuda_devices)

    assert client.resolve_device(device, compute_type) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" Hoy vamos a revisar...", "Hoy vamos a revisar"),
        ("...revisar el avance", "revisar el avance"),
        ("la semana... pasada", "la semana pasada"),
        ("quizás… bueno sí", "quizás bueno sí"),
        ("Frase normal.", "Frase normal."),
    ],
)
def test_clean_text_removes_ellipsis(raw: str, expected: str) -> None:
    assert client.clean_text(raw) == expected


def _transcribe_with(no_speech_prob: float, avg_logprob: float) -> list[client.WhisperSegment]:
    segment = SimpleNamespace(
        start=0.0, end=2.0, text=" Hola", no_speech_prob=no_speech_prob, avg_logprob=avg_logprob
    )
    whisper = client.WhisperClient.__new__(client.WhisperClient)  # sin cargar el modelo real
    whisper.language, whisper.beam_size, whisper.no_speech_threshold = "es", 1, 0.6
    whisper._model = SimpleNamespace(transcribe=lambda *args, **kwargs: ([segment], None))
    return whisper.transcribe(np.zeros(16_000, dtype=np.float32))


def test_good_text_over_music_is_kept() -> None:
    assert len(_transcribe_with(no_speech_prob=0.66, avg_logprob=-0.31)) == 1


def test_low_confidence_text_without_speech_is_dropped() -> None:
    assert _transcribe_with(no_speech_prob=0.9, avg_logprob=-1.4) == []
