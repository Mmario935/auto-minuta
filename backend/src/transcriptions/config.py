from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.transcriptions.constants import TranscriptionMechanism


class TranscriptionConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TRANSCRIPTION_", env_file=".env", extra="ignore")

    # window = texto gris, funciona en CPU | alignatt = cada palabra se escribe una vez, necesita
    # GPU para ir en vivo | auto = alignatt si hay GPU; si no, window.
    MECHANISM: TranscriptionMechanism = TranscriptionMechanism.WINDOW
    # Cada cuánto se procesa el audio nuevo. Vacío = el valor de cada mecanismo (window 2 s,
    # alignatt 1 s).
    STEP_SECONDS: float | None = Field(default=None, gt=0, le=5)
    PAUSE_SECONDS: float = Field(default=0.5, gt=0)  # pausa que da por terminada una frase
    # window: contexto máximo que se vuelve a transcribir. Whisper admite 30 s, pero el costo
    # en CPU sube después de 15.
    MAX_WINDOW_SECONDS: float = Field(default=15.0, ge=5, le=28)
    # alignatt: sin pausas, la línea se cierra en el próximo punto después de este tiempo.
    MAX_LINE_SECONDS: float = Field(default=20.0, ge=5)


transcription_settings = TranscriptionConfig()
