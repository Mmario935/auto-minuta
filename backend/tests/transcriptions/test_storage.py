from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.auth.models import AppUser
from src.transcriptions.constants import TranscriptionStatus
from src.transcriptions.schemas import Transcription, TranscriptionSegment
from src.transcriptions.storage import TranscriptionStore

STARTED_AT = datetime(2026, 12, 18, 13, 30, tzinfo=UTC)


@pytest.fixture
def store(session_factory: async_sessionmaker[AsyncSession]) -> TranscriptionStore:
    return TranscriptionStore(session_factory)


@pytest.fixture
async def user_id(session_factory: async_sessionmaker[AsyncSession]) -> UUID:
    return await _create_user(session_factory, "ana")


async def _create_user(session_factory: async_sessionmaker[AsyncSession], username: str) -> UUID:
    async with session_factory.begin() as db:
        user = AppUser(username=username)
        db.add(user)
    return user.id


def _transcription(user_id: UUID, started_at: datetime = STARTED_AT) -> Transcription:
    return Transcription(
        id=uuid4(),
        user_id=user_id,
        title="Reunión",
        status=TranscriptionStatus.RECORDING,
        language="es",
        model="base",
        started_at=started_at,
    )


def _segment(text: str, start: float = 0.0) -> TranscriptionSegment:
    return TranscriptionSegment(id=uuid4(), start_seconds=start, end_seconds=start + 1, text=text)


async def test_save_adds_only_new_segments_in_order(
    store: TranscriptionStore, user_id: UUID
) -> None:
    transcription = _transcription(user_id)
    await store.create(transcription)

    # Mismo tiempo de inicio: el orden lo da la posición, no el tiempo.
    transcription.segments += [_segment("uno"), _segment("dos")]
    await store.save(transcription)
    transcription.segments.append(_segment("tres"))
    transcription.duration_seconds = 3.5
    await store.save(transcription)
    await store.save(transcription)  # sin cambios: no duplica

    assert await store.get(transcription.id) == transcription


async def test_failed_save_is_completed_by_the_next_one(
    store: TranscriptionStore, user_id: UUID
) -> None:
    transcription = _transcription(user_id)
    await store.create(transcription)
    first = _segment("uno")
    transcription.segments += [first, first]  # id repetido: el guardado falla completo
    with pytest.raises(IntegrityError):
        await store.save(transcription)
    assert (await store.get(transcription.id)).segments == []

    transcription.segments = [first, _segment("dos")]
    await store.save(transcription)

    assert (await store.get(transcription.id)).segments == transcription.segments


async def test_list_for_user_excludes_other_users(
    store: TranscriptionStore, user_id: UUID, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    old = _transcription(user_id)
    recent = _transcription(user_id, STARTED_AT + timedelta(days=1))
    other = _transcription(await _create_user(session_factory, "beto"))
    for transcription in (old, recent, other):
        await store.create(transcription)

    assert [t.id for t in await store.list_for_user(user_id)] == [recent.id, old.id]


async def test_stop_interrupted_closes_only_open_transcriptions(
    store: TranscriptionStore, user_id: UUID
) -> None:
    interrupted = _transcription(user_id)
    finished = _transcription(user_id)
    for transcription in (interrupted, finished):
        await store.create(transcription)
    finished.status = TranscriptionStatus.STOPPED
    finished.ended_at = STARTED_AT + timedelta(hours=1)
    await store.save(finished)

    await store.stop_interrupted()

    recovered = await store.get(interrupted.id)
    assert recovered.status == TranscriptionStatus.STOPPED
    assert recovered.ended_at is not None
    assert await store.get(finished.id) == finished


async def test_get_unknown_returns_none(store: TranscriptionStore) -> None:
    assert await store.get(uuid4()) is None
