from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.audio.constants import AudioCaptureMode


class AudioConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AUDIO_", env_file=".env", extra="ignore")

    CAPTURE_MODE: AudioCaptureMode = AudioCaptureMode.LOCAL
    # Nombre (o parte del nombre) del dispositivo. None = el predeterminado del sistema.
    OUTPUT_DEVICE: str | None = None
    INPUT_DEVICE: str | None = None
    # Apagado por ahora: con parlantes, el micrófono vuelve a captar lo que suena en el PC y se
    # mezcla con eco. Volverá como una pista separada, al distinguir quién habla.
    CAPTURE_MICROPHONE: bool = False
    BLOCK_SECONDS: float = 0.5

    @field_validator("OUTPUT_DEVICE", "INPUT_DEVICE", mode="before")
    @classmethod
    def _empty_as_none(cls, value: str | None) -> str | None:
        return value or None


audio_settings = AudioConfig()
