import pytest
from httpx import AsyncClient


async def test_get_app_config(client: AsyncClient) -> None:
    response = await client.get("/api/v1/config")

    assert response.status_code == 200
    body = response.json()
    assert body["whisper_model"] == "fake"
    assert body["whisper_device"] == "cpu"


async def test_app_config_exposes_capture_mode(client: AsyncClient) -> None:
    response = await client.get("/api/v1/config")

    assert response.json()["audio_capture_mode"] == "local"


async def test_app_config_exposes_microphone_capture(client: AsyncClient) -> None:
    response = await client.get("/api/v1/config")

    assert response.json()["audio_capture_microphone"] is False


def test_production_rejects_local_capture(monkeypatch) -> None:
    from src import main
    from src.constants import Environment

    monkeypatch.setattr(main.settings, "ENVIRONMENT", Environment.PRODUCTION)
    with pytest.raises(RuntimeError, match="producción"):
        main.validate_settings()
