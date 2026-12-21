import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import NullPool, delete, make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.audio.dependencies import get_audio_source
from src.auth.models import AppUser
from src.config import settings
from src.database import get_db
from src.main import app
from src.transcriptions.dependencies import get_transcription_service
from src.transcriptions.pipelines.window import WindowConfig, WindowPipeline
from src.transcriptions.service import TranscriptionService
from src.transcriptions.storage import TranscriptionStore
from src.whisper.dependencies import get_transcriber
from tests.fakes import FakeAudioSource, FakeTranscriber, detect_loud_audio

ALLOWED_ORIGIN = "http://127.0.0.1:5173"
CREDENTIALS = {"username": "ana", "password": "contraseña-segura"}
BACKEND_DIR = Path(__file__).resolve().parents[1]

# Los tests usan su propia base, en el mismo servidor: nunca tocan los datos de la app.
APP_DATABASE_URL = make_url(str(settings.DATABASE_URL))
TEST_DATABASE_URL = APP_DATABASE_URL.set(database=f"{APP_DATABASE_URL.database}_test")


async def _recreate_test_database() -> None:
    engine = create_async_engine(APP_DATABASE_URL, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    name = engine.dialect.identifier_preparer.quote(TEST_DATABASE_URL.database)
    async with engine.connect() as connection:
        await connection.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
        await connection.execute(text(f"CREATE DATABASE {name}"))
    await engine.dispose()


@pytest.fixture(scope="session")
def _test_database() -> None:
    """Crea la base de pruebas desde cero con las migraciones reales."""
    asyncio.run(_recreate_test_database())
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["database_url"] = TEST_DATABASE_URL
    command.upgrade(config, "head")


@pytest.fixture
async def session_factory(_test_database: None) -> async_sessionmaker[AsyncSession]:
    # NullPool: cada test corre en su propio event loop y no puede heredar conexiones de otro.
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory.begin() as db:
        await db.execute(delete(AppUser))  # en cascada, borra también las transcripciones
    return factory


@pytest.fixture
def transcriber() -> FakeTranscriber:
    return FakeTranscriber()


@pytest.fixture
def audio_source() -> FakeAudioSource:
    return FakeAudioSource()


@pytest.fixture
def service(session_factory: async_sessionmaker[AsyncSession]) -> TranscriptionService:
    return TranscriptionService(
        store=TranscriptionStore(session_factory),
        pipeline_factory=partial(
            WindowPipeline, window=WindowConfig(step_seconds=1.0, max_seconds=3.0)
        ),
        speech_detector=detect_loud_audio,
    )


@pytest.fixture
def _override_dependencies(
    transcriber: FakeTranscriber,
    audio_source: FakeAudioSource,
    service: TranscriptionService,
    session_factory: async_sessionmaker[AsyncSession],
) -> Iterator[None]:
    async def get_test_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    # En los tests nunca se carga el modelo real ni se abren dispositivos de audio.
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[get_transcriber] = lambda: transcriber
    app.dependency_overrides[get_audio_source] = lambda: audio_source
    app.dependency_overrides[get_transcription_service] = lambda: service
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def anonymous_client(_override_dependencies: None) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def client(_override_dependencies: None) -> AsyncIterator[AsyncClient]:
    """Cliente con la sesión iniciada."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        await ac.post("/api/v1/auth/register", json=CREDENTIALS)
        yield ac


@asynccontextmanager
async def _no_lifespan(_) -> AsyncIterator[None]:
    yield  # no carga Whisper real: las dependencias se reemplazan arriba


@pytest.fixture
def sync_client(
    monkeypatch: pytest.MonkeyPatch, _override_dependencies: None
) -> Iterator[TestClient]:
    """Cliente síncrono con la sesión iniciada, para probar los WebSockets."""
    # Dentro del "with", TestClient usa un único event loop para todas las peticiones,
    # igual que el servidor real (si no, el pipeline quedaría hablándole a un loop cerrado).
    monkeypatch.setattr(app.router, "lifespan_context", _no_lifespan)
    with TestClient(app) as client:
        client.post("/api/v1/auth/register", json=CREDENTIALS)
        yield client
