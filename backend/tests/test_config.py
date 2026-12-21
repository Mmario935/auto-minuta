import pytest
from httpx import AsyncClient

from src.audio.config import audio_settings
from src.audio.constants import AudioCaptureMode

# El modo de captura se fija en cada test: no debe depender del .env de quien los corre.


async def test_get_app_config(client: AsyncClient) -> None:
    response = await client.get("/api/v1/config")

    assert response.status_code == 200
    body = response.json()
    assert body["whisper_model"] == "fake"
    assert body["whisper_device"] == "cpu"


async def test_app_config_exposes_capture_mode(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(audio_settings, "CAPTURE_MODE", AudioCaptureMode.BROWSER)

    response = await client.get("/api/v1/config")

    assert response.json()["audio_capture_mode"] == "browser"


async def test_app_config_exposes_microphone_capture(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(audio_settings, "CAPTURE_MICROPHONE", True)

    response = await client.get("/api/v1/config")

    assert response.json()["audio_capture_microphone"] is True


def test_production_rejects_local_capture(monkeypatch: pytest.MonkeyPatch) -> None:
    from src import main
    from src.constants import Environment

    monkeypatch.setattr(main.settings, "ENVIRONMENT", Environment.PRODUCTION)
    monkeypatch.setattr(audio_settings, "CAPTURE_MODE", AudioCaptureMode.LOCAL)
    with pytest.raises(RuntimeError, match="producción"):
        main.validate_settings()
