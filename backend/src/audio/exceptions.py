from fastapi import status

from src.exceptions import AppError


class AudioDeviceNotFound(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "AUDIO_DEVICE_NOT_FOUND"
    message = "No se encontró el dispositivo de audio. Revisa la configuración de sonido."


class AudioCaptureError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "AUDIO_CAPTURE_ERROR"
    message = "Falló la captura de audio."


class InvalidAudioBlock(ValueError):
    """El navegador envió un bloque que no es PCM int16 mono, o es demasiado grande."""
