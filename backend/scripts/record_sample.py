"""Graba unos segundos con LocalAudioSource (sistema + micrófono) y los guarda en un .wav.

Sirve para comprobar que se capta tanto lo que suena en el PC como tu voz.
Uso (desde backend/):  python -m scripts.record_sample [segundos] [salida.wav]
"""

import sys
import wave

import numpy as np

from src.audio.config import audio_settings
from src.audio.constants import SAMPLE_RATE
from src.audio.sources.local import LocalAudioSource
from src.preferences.service import load_saved_settings


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
    output = sys.argv[2] if len(sys.argv) > 2 else "muestra.wav"

    load_saved_settings()
    source = LocalAudioSource(audio_settings)
    source.start()
    print(f"Grabando {seconds:.0f} s: pon algo a sonar y habla al micrófono...")
    blocks: list[np.ndarray] = []
    try:
        while sum(len(b) for b in blocks) < seconds * SAMPLE_RATE:
            block = source.read(timeout=2.0)
            if block is not None:
                blocks.append(block)
    finally:
        source.stop()

    audio = np.concatenate(blocks)
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes((audio * 32767).astype(np.int16).tobytes())

    rms = float(np.sqrt(np.mean(audio**2)))
    print(f"Guardado en {output} ({len(audio) / SAMPLE_RATE:.1f} s, volumen RMS {rms:.4f})")


if __name__ == "__main__":
    main()
