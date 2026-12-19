from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class WhisperConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WHISPER_", env_file=".env", extra="ignore")

    # --- Comunes ---
    # En CPU, "small" no alcanza a transcribir en tiempo real; "base" sí (y con buena precisión).
    MODEL: str = "base"
    DEVICE: str = "auto"  # auto | cpu | cuda
    LANGUAGE: str = "es"
    BEAM_SIZE: int = Field(default=1, ge=1)  # 1 = búsqueda greedy, más rápida

    # --- Ventana (texto gris, faster-whisper) ---
    COMPUTE_TYPE: str = "auto"  # auto | int8 | float16 | ...
    CPU_THREADS: int = 0  # 0 = usar todos los núcleos lógicos del equipo
    # Se descartan segmentos con alta probabilidad de "no hay voz" (alucinaciones en silencio).
    NO_SPEECH_THRESHOLD: float = 0.6

    # --- AlignAtt (SimulStreaming) ---
    # Una palabra se escribe solo si Whisper la ubica a más de esta cantidad de cuadros
    # (20 ms c/u) del final del audio. Más alto = espera más y se equivoca menos.
    FRAME_THRESHOLD: int = Field(default=25, ge=1)
    AUDIO_MAX_SECONDS: float = Field(default=30.0, ge=5, le=30)  # contexto (máximo 30 s)


whisper_settings = WhisperConfig()
