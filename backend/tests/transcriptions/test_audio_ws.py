import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.audio.sources.browser import BrowserAudioSource
from tests.conftest import ALLOWED_ORIGIN

BASE = "/api/v1/transcriptions"
ORIGIN = {"origin": ALLOWED_ORIGIN}
# 0,5 s de "voz" (todo lo que no es cero lo es para el detector falso), como lo envía el navegador.
VOICE_BLOCK = np.full(8_000, 16_384, dtype="<i2").tobytes()


@pytest.fixture
def audio_source() -> BrowserAudioSource:
    # Reemplaza la fuente falsa de conftest: en este archivo se graba en modo browser.
    return BrowserAudioSource()


def test_audio_from_browser_is_transcribed(sync_client: TestClient) -> None:
    url = f"{BASE}/{sync_client.post(BASE).json()['id']}"

    with (
        sync_client.websocket_connect(f"{url}/stream", headers=ORIGIN) as stream,
        sync_client.websocket_connect(f"{url}/audio", headers=ORIGIN) as audio,
    ):
        for _ in range(8):  # 4 s: más que la ventana máxima de los tests (3 s)
            audio.send_bytes(VOICE_BLOCK)
        while stream.receive_json()["type"] != "segment":
            pass

    stopped = sync_client.post(f"{url}/stop").json()
    assert stopped["segments"]
    assert stopped["duration_seconds"] > 0


def test_audio_rejects_foreign_origin(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]

    with (
        pytest.raises(WebSocketDisconnect) as exc,
        sync_client.websocket_connect(
            f"{BASE}/{transcription_id}/audio", headers={"origin": "https://evil.example"}
        ) as ws,
    ):
        ws.receive_bytes()
    assert exc.value.code == 1008
    sync_client.post(f"{BASE}/{transcription_id}/stop")


def test_audio_rejects_finished_transcription(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]
    sync_client.post(f"{BASE}/{transcription_id}/stop")

    with (
        pytest.raises(WebSocketDisconnect) as exc,
        sync_client.websocket_connect(f"{BASE}/{transcription_id}/audio", headers=ORIGIN) as ws,
    ):
        ws.receive_bytes()
    assert exc.value.code == 1008


def test_audio_closes_on_invalid_data(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]

    with sync_client.websocket_connect(f"{BASE}/{transcription_id}/audio", headers=ORIGIN) as ws:
        ws.send_text("no es audio")
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_bytes()
    assert exc.value.code == 1003
    sync_client.post(f"{BASE}/{transcription_id}/stop")
