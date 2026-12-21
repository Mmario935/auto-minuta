from src.audio.constants import AudioCaptureMode
from src.models import CustomModel


class AppConfigResponse(CustomModel):
    """Configuración pública que el frontend necesita para saber cómo comportarse."""

    app_version: str
    audio_capture_mode: AudioCaptureMode
    audio_capture_microphone: bool  # en modo browser, si el navegador debe pedir el micrófono
    whisper_model: str
    whisper_device: str
