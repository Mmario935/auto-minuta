import asyncio
import json
from collections.abc import Iterator
from functools import partial
from pathlib import Path

import pytest
from httpx import AsyncClient

from src.audio.devices import AudioDevices
from src.config import settings
from src.constants import Environment
from src.main import app
from src.preferences import service as preferences
from src.preferences.dependencies import get_audio_devices
from src.transcriptions import engine as engines
from src.transcriptions.constants import TranscriptionMechanism
from src.transcriptions.engine import Engine
from src.transcriptions.pipelines.window import WindowConfig, WindowPipeline
from src.whisper.config import whisper_settings
from tests.fakes import FakeTranscriber

URL = "/api/v1/settings"


def _engine(name: str = "fake") -> Engine:
    transcriber = FakeTranscriber()
    transcriber.model_name = name
    factory = partial(WindowPipeline, window=WindowConfig(step_seconds=1.0, max_seconds=3.0))
    return Engine(transcriber, factory, TranscriptionMechanism.WINDOW)


@pytest.fixture
def loads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Modelos que se pidió cargar. El motor falso toma el nombre de los ajustes vigentes."""
    loaded: list[str] = []

    def load() -> Engine:
        loaded.append(whisper_settings.MODEL)
        if whisper_settings.MODEL == "large-v3":
            raise RuntimeError("no cabe")
        return _engine(whisper_settings.MODEL)

    monkeypatch.setattr(engines, "load_engine", load)
    return loaded


@pytest.fixture(autouse=True)
def _isolated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, loads: list[str], _override_dependencies: None
) -> Iterator[None]:
    before = preferences.current_settings()
    monkeypatch.setattr(settings, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(settings, "ENVIRONMENT", Environment.LOCAL)
    app.state.engine = _engine()
    app.dependency_overrides[get_audio_devices] = lambda: AudioDevices(["Parlantes"], ["Mic"])
    yield
    preferences.apply_settings(before)
    del app.state.engine


async def _values(client: AsyncClient, **changes) -> dict:
    return {**(await client.get(URL)).json()["values"], **changes}


async def test_requires_session(anonymous_client: AsyncClient) -> None:
    assert (await anonymous_client.get(URL)).status_code == 401
    assert (await anonymous_client.put(URL, json={})).status_code == 401


async def test_get_describes_values_and_devices(client: AsyncClient) -> None:
    body = (await client.get(URL)).json()

    assert body["editable"] is True
    assert body["engine"]["model"] == "fake"
    assert body["output_devices"] == ["Parlantes"]
    assert body["values"]["pause_seconds"] > 0


async def test_changing_the_model_reloads_and_saves(client: AsyncClient, loads: list[str]) -> None:
    values = await _values(client, model="tiny", vocabulary="Need for Speed")

    response = await client.put(URL, json=values)

    assert response.status_code == 200
    assert loads == ["tiny"]
    assert response.json()["engine"]["model"] == "tiny"
    saved = json.loads(settings.SETTINGS_FILE.read_text(encoding="utf-8"))
    assert saved == {"model": "tiny", "vocabulary": "Need for Speed"}  # solo lo que cambió


async def test_audio_changes_do_not_reload_the_model(client: AsyncClient, loads: list[str]) -> None:
    values = await _values(client, output_device="Parlantes")

    assert (await client.put(URL, json=values)).status_code == 200
    assert loads == []


async def test_failed_load_restores_previous_settings(
    client: AsyncClient, loads: list[str]
) -> None:
    await client.put(URL, json=await _values(client, model="tiny"))

    response = await client.put(URL, json=await _values(client, model="large-v3"))

    assert response.status_code == 503
    assert response.json()["code"] == "ENGINE_LOAD_FAILED"
    assert loads == ["tiny", "large-v3", "tiny"]
    assert (await client.get(URL)).json()["values"]["model"] == "tiny"
    assert json.loads(settings.SETTINGS_FILE.read_text())["model"] == "tiny"


@pytest.mark.parametrize(
    "change",
    [{"model": "otro/modelo"}, {"beam_size": 0}, {"device": "tpu"}, {"desconocido": 1}],
)
async def test_invalid_values_are_rejected(
    client: AsyncClient, loads: list[str], change: dict
) -> None:
    assert (await client.put(URL, json=await _values(client, **change))).status_code == 422
    assert loads == []


async def test_cannot_change_while_recording(client: AsyncClient, loads: list[str]) -> None:
    recording = (await client.post("/api/v1/transcriptions")).json()

    response = await client.put(URL, json=await _values(client, model="tiny"))

    assert response.status_code == 409
    assert response.json()["code"] == "RECORDING_IN_PROGRESS"
    assert loads == []
    await client.post(f"/api/v1/transcriptions/{recording['id']}/stop")


async def test_cannot_record_while_applying(client: AsyncClient, service) -> None:
    async with service.reconfiguring():
        response = await asyncio.wait_for(client.post("/api/v1/transcriptions"), timeout=2)

    assert response.status_code == 409
    assert response.json()["code"] == "SETTINGS_BEING_APPLIED"


async def test_shared_server_is_read_only(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    values = await _values(client, model="tiny")
    monkeypatch.setattr(settings, "ENVIRONMENT", Environment.STAGING)

    assert (await client.get(URL)).json()["editable"] is False
    assert (await client.put(URL, json=values)).status_code == 403


def test_saved_settings_are_loaded_on_start() -> None:
    settings.SETTINGS_FILE.write_text('{"model": "small", "ya_no_existe": 1}', encoding="utf-8")

    preferences.load_saved_settings()

    assert whisper_settings.MODEL == "small"


@pytest.mark.parametrize("content", ["{roto", "[]", '{"beam_size": -3}'])
def test_damaged_file_is_ignored(content: str) -> None:
    before = preferences.current_settings()
    settings.SETTINGS_FILE.write_text(content, encoding="utf-8")

    preferences.load_saved_settings()

    assert preferences.current_settings() == before
