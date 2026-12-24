from types import SimpleNamespace

import numpy as np

from src.whisper import faster


def _transcribe_with(no_speech_prob: float, avg_logprob: float) -> list:
    segment = SimpleNamespace(
        start=0.0, end=2.0, text=" Hola", no_speech_prob=no_speech_prob, avg_logprob=avg_logprob
    )
    whisper = faster.FasterWhisperClient.__new__(faster.FasterWhisperClient)  # sin modelo real
    whisper.language, whisper.beam_size, whisper.no_speech_threshold = "es", 1, 0.6
    whisper.hotwords = None
    whisper._model = SimpleNamespace(transcribe=lambda *args, **kwargs: ([segment], None))
    return whisper.transcribe(np.zeros(16_000, dtype=np.float32))


def test_good_text_over_music_is_kept() -> None:
    assert len(_transcribe_with(no_speech_prob=0.66, avg_logprob=-0.31)) == 1


def test_low_confidence_text_without_speech_is_dropped() -> None:
    assert _transcribe_with(no_speech_prob=0.9, avg_logprob=-1.4) == []


def test_vocabulary_hint() -> None:
    assert faster.vocabulary_hint("  ", "es") is None
    assert "Se mencionan: Zelda, Kubernetes." in faster.vocabulary_hint("Zelda, Kubernetes,", "es")
    assert faster.vocabulary_hint("Zelda", "en") == "Zelda."
