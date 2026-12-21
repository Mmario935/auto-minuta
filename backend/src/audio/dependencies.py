from src.audio.config import audio_settings
from src.audio.constants import AudioCaptureMode
from src.audio.sources.base import AudioSource
from src.audio.sources.browser import BrowserAudioSource


async def get_audio_source() -> AudioSource:
    """Crea la fuente de audio según AUDIO_CAPTURE_MODE. Una instancia por grabación."""
    if audio_settings.CAPTURE_MODE == AudioCaptureMode.LOCAL:
        from src.audio.sources.local import LocalAudioSource  # abre dispositivos: solo si se usa

        return LocalAudioSource(audio_settings)
    return BrowserAudioSource()
