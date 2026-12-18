from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class TranscriptionConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TRANSCRIPTION_", env_file=".env", extra="ignore")

    STEP_SECONDS: float = Field(default=2.0, gt=0)  # cada cuánto se actualiza el texto en vivo
    PAUSE_SECONDS: float = Field(default=0.5, gt=0)  # pausa que da por terminada una frase
    # Contexto máximo que se vuelve a transcribir. Whisper admite 30 s, pero el costo en CPU
    # sube después de 15.
    MAX_WINDOW_SECONDS: float = Field(default=15.0, ge=5, le=28)
    DATA_DIR: Path = Path("data/transcriptions")

    @field_validator("DATA_DIR", mode="after")
    @classmethod
    def _relative_to_backend(cls, value: Path) -> Path:
        # Las rutas relativas se resuelven desde backend/, no desde donde se lance el servidor.
        return value if value.is_absolute() else BACKEND_DIR / value


transcription_settings = TranscriptionConfig()
