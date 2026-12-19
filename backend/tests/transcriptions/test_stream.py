import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.main import app
from tests.conftest import ALLOWED_ORIGIN, CREDENTIALS

BASE = "/api/v1/transcriptions"


@asynccontextmanager
async def _no_lifespan(_) -> AsyncIterator[None]:
    yield  # no carga Whisper real: las dependencias se reemplazan en conftest


@pytest.fixture
def sync_client(
    monkeypatch: pytest.MonkeyPatch, _override_dependencies: None
) -> Iterator[TestClient]:
    # Dentro del "with", TestClient usa un único event loop para todas las peticiones,
    # igual que el servidor real (si no, el pipeline quedaría hablándole a un loop cerrado).
    monkeypatch.setattr(app.router, "lifespan_context", _no_lifespan)
    with TestClient(app) as client:
        client.post("/api/v1/auth/register", json=CREDENTIALS)
        yield client


def _stream_url(transcription_id: str) -> str:
    return f"{BASE}/{transcription_id}/stream"


def test_stream_rejects_foreign_origin(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]

    with (
        pytest.raises(WebSocketDisconnect) as exc,
        sync_client.websocket_connect(
            _stream_url(transcription_id), headers={"origin": "https://evil.example"}
        ) as ws,
    ):
        ws.receive_json()
    assert exc.value.code == 1008
    sync_client.post(f"{BASE}/{transcription_id}/stop")


def test_stream_requires_session(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]
    sync_client.post(f"{BASE}/{transcription_id}/stop")
    sync_client.cookies.clear()

    with (
        pytest.raises(WebSocketDisconnect) as exc,
        sync_client.websocket_connect(
            _stream_url(transcription_id), headers={"origin": ALLOWED_ORIGIN}
        ) as ws,
    ):
        ws.receive_json()
    assert exc.value.code == 1008


def test_stream_rejects_unknown_transcription(sync_client: TestClient) -> None:
    with (
        pytest.raises(WebSocketDisconnect) as exc,
        sync_client.websocket_connect(
            _stream_url("00000000-0000-0000-0000-000000000000"),
            headers={"origin": ALLOWED_ORIGIN},
        ) as ws,
    ):
        ws.receive_json()
    assert exc.value.code == 1008


def test_stream_sends_live_segments_and_closes_on_stop(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]

    with sync_client.websocket_connect(
        _stream_url(transcription_id), headers={"origin": ALLOWED_ORIGIN}
    ) as ws:
        messages = [ws.receive_json()]  # estado inicial (o segmentos previos)
        while not any(m["type"] == "segment" for m in messages):
            messages.append(ws.receive_json())

        sync_client.post(f"{BASE}/{transcription_id}/stop")
        while messages[-1] != {"type": "status", "data": {"status": "stopped"}}:
            messages.append(ws.receive_json())
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()

    partials = [m["data"] for m in messages if m["type"] == "partial"]
    assert any(p["text"] for p in partials)
    segment = next(m for m in messages if m["type"] == "segment")
    assert segment["data"]["text"].startswith("bloque")


def test_stream_of_finished_transcription_replays_segments(sync_client: TestClient) -> None:
    transcription_id = sync_client.post(BASE).json()["id"]
    time.sleep(0.4)
    stopped = sync_client.post(f"{BASE}/{transcription_id}/stop").json()

    with sync_client.websocket_connect(
        _stream_url(transcription_id), headers={"origin": ALLOWED_ORIGIN}
    ) as ws:
        replayed = [ws.receive_json() for _ in stopped["segments"]]
        final_status = ws.receive_json()

    assert [m["data"]["text"] for m in replayed] == [s["text"] for s in stopped["segments"]]
    assert final_status == {"type": "status", "data": {"status": "stopped"}}
