"""Transcribe un archivo .wav (PCM de 16 bits) con la configuración de Whisper vigente.

Uso (desde backend/):  python -m scripts.transcribe_file ruta/al/audio.wav
"""

import sys
import time
import wave

import numpy as np

from src.preferences.service import load_saved_settings
from src.whisper.client import SAMPLE_RATE
from src.whisper.config import whisper_settings
from src.whisper.faster import FasterWhisperClient


def read_wav(path: str) -> np.ndarray:
    """Lee un .wav PCM de 16 bits y lo devuelve como float32 mono a 16 kHz."""
    with wave.open(path, "rb") as wav:
        if wav.getsampwidth() != 2:
            sys.exit("El .wav debe ser PCM de 16 bits.")
        channels, rate = wav.getnchannels(), wav.getframerate()
        frames = wav.readframes(wav.getnframes())

    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != SAMPLE_RATE:
        target_length = int(len(audio) * SAMPLE_RATE / rate)
        positions = np.linspace(0, len(audio) - 1, target_length)
        audio = np.interp(positions, np.arange(len(audio)), audio).astype(np.float32)
    return audio


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m scripts.transcribe_file <archivo .wav>")

    audio = read_wav(sys.argv[1])
    load_saved_settings()
    client = FasterWhisperClient(whisper_settings)

    started = time.perf_counter()
    segments = client.transcribe(audio)
    elapsed = time.perf_counter() - started

    for segment in segments:
        print(f"[{segment.start_seconds:6.1f} - {segment.end_seconds:6.1f}] {segment.text}")
    duration = len(audio) / SAMPLE_RATE
    print(f"\nAudio: {duration:.1f} s | Transcripción: {elapsed:.1f} s | {client.device}")


if __name__ == "__main__":
    main()
