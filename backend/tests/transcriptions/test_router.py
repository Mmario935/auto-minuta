import asyncio
from uuid import uuid4

import pytest
from httpx import AsyncClient

from src.transcriptions.storage import TranscriptionStore
from tests.conftest import CREDENTIALS
from tests.fakes import FakeAudioSource

BASE = "/api/v1/transcriptions"


async def _record(client: AsyncClient, seconds: float = 0.4) -> str:
    response = await client.post(BASE)
    assert response.status_code == 201
    await asyncio.sleep(seconds)
    return response.json()["id"]


async def test_full_recording_flow(client: AsyncClient) -> None:
    transcription_id = await _record(client)

    paused = await client.post(f"{BASE}/{transcription_id}/pause")
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"

    resumed = await client.post(f"{BASE}/{transcription_id}/resume")
    assert resumed.json()["status"] == "recording"
    await asyncio.sleep(0.3)

    stopped = await client.post(f"{BASE}/{transcription_id}/stop")
    body = stopped.json()
    assert stopped.status_code == 200
    assert body["status"] == "stopped"
    assert body["ended_at"] is not None
    assert body["segments"], "debería haber al menos un segmento transcrito"
    assert body["duration_seconds"] > 0

    saved = await client.get(f"{BASE}/{transcription_id}")  # ya no está en memoria
    assert saved.json() == body


async def test_segments_have_increasing_times(client: AsyncClient) -> None:
    transcription_id = await _record(client, seconds=0.8)
    body = (await client.post(f"{BASE}/{transcription_id}/stop")).json()

    starts = [segment["start_seconds"] for segment in body["segments"]]
    assert starts == sorted(starts)
    assert len(starts) >= 2


async def test_pause_releases_audio_source(
    client: AsyncClient, audio_source: FakeAudioSource
) -> None:
    transcription_id = await _record(client)

    await client.post(f"{BASE}/{transcription_id}/pause")
    assert audio_source.running is False

    await client.post(f"{BASE}/{transcription_id}/resume")
    assert audio_source.running is True
    await client.post(f"{BASE}/{transcription_id}/stop")


async def test_only_one_recording_at_a_time(client: AsyncClient) -> None:
    transcription_id = await _record(client, seconds=0)

    second = await client.post(BASE)

    assert second.status_code == 409
    assert second.json()["code"] == "RECORDING_IN_PROGRESS"
    await client.post(f"{BASE}/{transcription_id}/stop")


async def test_recording_stops_if_it_cannot_be_saved(
    client: AsyncClient, audio_source: FakeAudioSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_) -> None:
        raise ConnectionError("la base no responde")

    with monkeypatch.context() as patch:
        patch.setattr(TranscriptionStore, "create", fail)
        with pytest.raises(ConnectionError):
            await client.post(BASE)
    assert audio_source.running is False

    transcription_id = await _record(client, seconds=0)  # no quedó bloqueada
    await client.post(f"{BASE}/{transcription_id}/stop")


async def test_invalid_state_transitions(client: AsyncClient) -> None:
    transcription_id = await _record(client, seconds=0)

    assert (await client.post(f"{BASE}/{transcription_id}/resume")).status_code == 409
    await client.post(f"{BASE}/{transcription_id}/stop")
    assert (await client.post(f"{BASE}/{transcription_id}/stop")).status_code == 409
    assert (await client.post(f"{BASE}/{transcription_id}/pause")).status_code == 409


async def test_unknown_transcription_returns_404(client: AsyncClient) -> None:
    response = await client.get(f"{BASE}/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {
        "code": "TRANSCRIPTION_NOT_FOUND",
        "message": "La transcripción no existe.",
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", ""),
        ("GET", ""),
        ("GET", "/{id}"),
        ("POST", "/{id}/pause"),
        ("POST", "/{id}/resume"),
        ("POST", "/{id}/stop"),
        ("GET", "/{id}/export"),
    ],
)
async def test_every_route_requires_session(
    anonymous_client: AsyncClient, method: str, path: str
) -> None:
    response = await anonymous_client.request(method, BASE + path.format(id=uuid4()))

    assert response.status_code == 401
    assert response.json()["code"] == "NOT_AUTHENTICATED"


async def test_users_cannot_access_each_others_transcriptions(
    client: AsyncClient, anonymous_client: AsyncClient
) -> None:
    transcription_id = await _record(client)
    other = anonymous_client
    await other.post("/api/v1/auth/register", json=CREDENTIALS | {"username": "beto"})

    # También mientras se graba: en ese momento la transcripción está en memoria.
    assert (await other.get(BASE)).json() == []
    assert (await other.get(f"{BASE}/{transcription_id}")).status_code == 404
    assert (await other.post(f"{BASE}/{transcription_id}/stop")).status_code == 404
    assert (await other.get(f"{BASE}/{transcription_id}/export")).status_code == 404

    stopped = await client.post(f"{BASE}/{transcription_id}/stop")
    assert stopped.status_code == 200
    assert (await other.get(BASE)).json() == []
    assert (await other.get(f"{BASE}/{transcription_id}")).status_code == 404


async def test_invalid_id_is_rejected(client: AsyncClient) -> None:
    response = await client.get(f"{BASE}/..%2F..%2Fsecret")

    assert response.status_code in (404, 422)


async def test_list_returns_summaries_newest_first(client: AsyncClient) -> None:
    first = await _record(client, seconds=0.1)
    await client.post(f"{BASE}/{first}/stop")
    second = await _record(client, seconds=0.1)
    await client.post(f"{BASE}/{second}/stop")

    response = await client.get(BASE)

    items = response.json()
    assert [item["id"] for item in items] == [second, first]
    assert "segments" not in items[0]


async def test_get_returns_live_transcription(client: AsyncClient) -> None:
    transcription_id = await _record(client)

    response = await client.get(f"{BASE}/{transcription_id}")

    assert response.json()["status"] == "recording"
    await client.post(f"{BASE}/{transcription_id}/stop")


async def test_export_markdown(client: AsyncClient) -> None:
    transcription_id = await _record(client)
    await client.post(f"{BASE}/{transcription_id}/stop")

    response = await client.get(f"{BASE}/{transcription_id}/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.headers["content-disposition"].startswith('attachment; filename="minuta-')
    assert "**[00:00]** bloque " in response.text
