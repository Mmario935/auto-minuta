"""Descarga el modelo de Whisper que usará este equipo, para que la app abra rápido.

Uso (desde backend/):  python -m scripts.download_model
"""

import sys

from faster_whisper import download_model

from src.preferences.service import load_saved_settings
from src.whisper.client import resolve_device, resolve_model
from src.whisper.config import whisper_settings


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    load_saved_settings()
    device, _ = resolve_device(whisper_settings.DEVICE, whisper_settings.COMPUTE_TYPE)
    model = resolve_model(whisper_settings.MODEL, device)
    print(f"Modelo '{model}' ({device})...", flush=True)
    download_model(model)


if __name__ == "__main__":
    main()
