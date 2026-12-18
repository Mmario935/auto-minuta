from collections.abc import Callable

import numpy as np
from faster_whisper.vad import VadOptions, get_speech_timestamps

from src.audio.constants import SAMPLE_RATE

MIN_SPEECH_MS = 250  # más corto que esto suele ser un clic o un golpe, no una palabra

# Recibe audio y la pausa mínima (en segundos); devuelve los tramos con voz como (inicio, fin).
SpeechDetector = Callable[[np.ndarray, float], list[tuple[int, int]]]


def detect_speech(audio: np.ndarray, min_pause_seconds: float) -> list[tuple[int, int]]:
    """Tramos de `audio` con voz, en muestras, según Silero VAD (viene con faster-whisper).

    Dos tramos se separan solo si entre ellos hay una pausa de al menos `min_pause_seconds`.
    """
    options = VadOptions(
        min_speech_duration_ms=MIN_SPEECH_MS,
        min_silence_duration_ms=int(min_pause_seconds * 1000),
        speech_pad_ms=0,
    )
    spans = get_speech_timestamps(audio, options, sampling_rate=SAMPLE_RATE)
    return [(int(span["start"]), int(span["end"])) for span in spans]
