"""Ajustes que se cambian desde la app.

Los valores iniciales son los de cada dominio (y su .env, si define alguno). Aquí se guarda en
un JSON solo lo que el usuario cambió, y se aplica encima: el resto de la app sigue leyendo
`whisper_settings`, `audio_settings` y `transcription_settings` sin saber de dónde salió cada valor.
"""

import json
import logging
import os
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings

from src.audio.config import audio_settings
from src.config import settings
from src.preferences.schemas import AppSettings
from src.transcriptions.config import transcription_settings
from src.whisper.config import whisper_settings

logger = logging.getLogger(__name__)

# Ajuste -> dónde vive.
_SOURCES: dict[str, tuple[BaseSettings, str]] = {
    "model": (whisper_settings, "MODEL"),
    "device": (whisper_settings, "DEVICE"),
    "language": (whisper_settings, "LANGUAGE"),
    "vocabulary": (whisper_settings, "VOCABULARY"),
    "beam_size": (whisper_settings, "BEAM_SIZE"),
    "compute_type": (whisper_settings, "COMPUTE_TYPE"),
    "cpu_threads": (whisper_settings, "CPU_THREADS"),
    "frame_threshold": (whisper_settings, "FRAME_THRESHOLD"),
    "audio_max_seconds": (whisper_settings, "AUDIO_MAX_SECONDS"),
    "capture_mode": (audio_settings, "CAPTURE_MODE"),
    "capture_microphone": (audio_settings, "CAPTURE_MICROPHONE"),
    "output_device": (audio_settings, "OUTPUT_DEVICE"),
    "input_device": (audio_settings, "INPUT_DEVICE"),
    "mechanism": (transcription_settings, "MECHANISM"),
    "step_seconds": (transcription_settings, "STEP_SECONDS"),
    "pause_seconds": (transcription_settings, "PAUSE_SECONDS"),
    "max_window_seconds": (transcription_settings, "MAX_WINDOW_SECONDS"),
    "max_line_seconds": (transcription_settings, "MAX_LINE_SECONDS"),
}
# Se leen al empezar cada grabación: cambiarlos no obliga a recargar el modelo.
_AUDIO_FIELDS = {name for name, (source, _) in _SOURCES.items() if source is audio_settings}


def current_settings() -> AppSettings:
    # Sin validar: un valor raro en el .env no debe impedir abrir la página para corregirlo.
    return AppSettings.model_construct(
        **{name: getattr(source, attribute) for name, (source, attribute) in _SOURCES.items()}
    )


DEFAULT_SETTINGS = current_settings()


def apply_settings(values: AppSettings) -> None:
    for name, (source, attribute) in _SOURCES.items():
        setattr(source, attribute, getattr(values, name))


def needs_new_engine(before: AppSettings, after: AppSettings) -> bool:
    return any(
        getattr(before, name) != getattr(after, name) for name in _SOURCES.keys() - _AUDIO_FIELDS
    )


def save_settings(values: AppSettings) -> None:
    changed = {
        name: value
        for name, value in values.model_dump(mode="json").items()
        if getattr(values, name) != getattr(DEFAULT_SETTINGS, name)
    }
    path: Path = settings.SETTINGS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(changed, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)  # nunca queda un archivo a medio escribir


def load_saved_settings() -> None:
    """Aplica lo guardado, al arrancar. Un archivo dañado se ignora: la app debe poder abrir."""
    path: Path = settings.SETTINGS_FILE
    if not path.is_file():
        return
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        merged = {**DEFAULT_SETTINGS.model_dump(), **saved}
        apply_settings(AppSettings.model_validate(merged))
    except (OSError, ValueError, TypeError, ValidationError) as exc:
        logger.warning("Se ignoran los ajustes guardados en %s: %s", path, exc)
