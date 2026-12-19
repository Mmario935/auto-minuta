from collections.abc import AsyncIterator, Iterator
from functools import partial
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.audio.dependencies import get_audio_source
from src.main import app
from src.transcriptions.dependencies import get_transcription_service
from src.transcriptions.pipelines.window import WindowConfig, WindowPipeline
from src.transcriptions.service import TranscriptionService
from src.transcriptions.storage import JsonTranscriptionStore
from src.whisper.dependencies import get_transcriber
from tests.fakes import FakeAudioSource, FakeTranscriber, detect_loud_audio

ALLOWED_ORIGIN = "http://localhost:5173"


@pytest.fixture
def transcriber() -> FakeTranscriber:
    return FakeTranscriber()


@pytest.fixture
def audio_source() -> FakeAudioSource:
    return FakeAudioSource()


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "transcriptions"


@pytest.fixture
def service(data_dir: Path) -> TranscriptionService:
    return TranscriptionService(
        store=JsonTranscriptionStore(data_dir),
        pipeline_factory=partial(
            WindowPipeline, window=WindowConfig(step_seconds=1.0, max_seconds=3.0)
        ),
        speech_detector=detect_loud_audio,
    )


@pytest.fixture(autouse=True)
def _override_dependencies(
    transcriber: FakeTranscriber, audio_source: FakeAudioSource, service: TranscriptionService
) -> Iterator[None]:
    # En los tests nunca se carga el modelo real ni se abren dispositivos de audio.
    app.dependency_overrides[get_transcriber] = lambda: transcriber
    app.dependency_overrides[get_audio_source] = lambda: audio_source
    app.dependency_overrides[get_transcription_service] = lambda: service
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
