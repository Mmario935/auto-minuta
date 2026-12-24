from typing import Annotated, Literal

from faster_whisper import available_models
from pydantic import ConfigDict, Field, StringConstraints, field_validator

from src.audio.constants import AudioCaptureMode
from src.models import CustomModel
from src.transcriptions.constants import TranscriptionMechanism

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class AppSettings(CustomModel):
    """Todo lo que se puede cambiar desde la página de Ajustes."""

    # --- Básicos ---
    model: ShortText
    device: Literal["auto", "cpu", "cuda"]
    language: Annotated[str, StringConstraints(pattern=r"^(auto|[a-z]{2,3})$")]
    # Whisper solo mira los últimos ~220 tokens: una lista más larga se cortaría sin avisar.
    vocabulary: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
    capture_microphone: bool
    output_device: ShortText | None
    input_device: ShortText | None

    # --- Avanzados ---
    capture_mode: AudioCaptureMode
    mechanism: TranscriptionMechanism
    beam_size: int = Field(ge=1, le=10)
    compute_type: ShortText
    cpu_threads: int = Field(ge=0, le=256)
    step_seconds: float | None = Field(gt=0, le=5)
    pause_seconds: float = Field(gt=0, le=5)
    max_window_seconds: float = Field(ge=5, le=28)
    max_line_seconds: float = Field(ge=5, le=120)
    frame_threshold: int = Field(ge=1, le=500)
    audio_max_seconds: float = Field(ge=5, le=30)


class AppSettingsUpdate(AppSettings):
    model_config = ConfigDict(extra="forbid")

    @field_validator("model")
    @classmethod
    def _known_model(cls, value: str) -> str:
        # Cualquier otro nombre se buscaría y descargaría de Hugging Face.
        if value != "auto" and value not in available_models():
            raise ValueError("Modelo desconocido.")
        return value


class GpuInfo(CustomModel):
    name: str
    memory_mb: int


class EngineInfo(CustomModel):
    """Lo que se está usando de verdad, una vez resueltos los valores "auto"."""

    model: str
    device: str
    mechanism: TranscriptionMechanism
    warning: str | None


class SettingsResponse(CustomModel):
    editable: bool
    values: AppSettings
    defaults: AppSettings
    engine: EngineInfo
    gpu: GpuInfo | None
    output_devices: list[str]
    input_devices: list[str]
