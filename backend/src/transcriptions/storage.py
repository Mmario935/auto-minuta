from uuid import UUID

from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from src.transcriptions import models
from src.transcriptions.constants import TranscriptionStatus
from src.transcriptions.schemas import Transcription, TranscriptionSummary


class TranscriptionStore:
    """Guarda las transcripciones en Postgres. Es la única pieza que sabe dónde viven los datos.

    Abre una sesión por operación en vez de usar la de la petición (get_db): durante una
    grabación se guarda en segundo plano, fuera de cualquier petición.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def create(self, transcription: Transcription) -> None:
        async with self._session_factory.begin() as db:
            db.add(models.Transcription(**transcription.model_dump(exclude={"segments"})))

    async def save(self, transcription: Transcription) -> None:
        """Actualiza el estado y agrega los segmentos que la base aún no tiene.

        Los segmentos solo se agregan al final, así que los que faltan son los que siguen a los
        ya guardados. Si un guardado falla, el siguiente incluye lo que quedó pendiente.
        """
        # La foto se toma antes del primer await: la grabación puede seguir agregando segmentos.
        segments = list(transcription.segments)
        changes = transcription.model_dump(include={"status", "ended_at", "duration_seconds"})

        async with self._session_factory.begin() as db:
            await db.execute(
                update(models.Transcription)
                .where(models.Transcription.id == transcription.id)
                .values(**changes)
            )
            saved = await db.scalar(
                select(func.count())
                .select_from(models.TranscriptionSegment)
                .where(models.TranscriptionSegment.transcription_id == transcription.id)
            )
            rows = [
                {
                    "transcription_id": transcription.id,
                    "position": position,
                    **segment.model_dump(),
                }
                for position, segment in enumerate(segments[saved:], start=saved)
            ]
            if rows:
                await db.execute(insert(models.TranscriptionSegment), rows)

    async def get(self, transcription_id: UUID) -> Transcription | None:
        async with self._session_factory() as db:
            row = await db.get(
                models.Transcription,
                transcription_id,
                options=[selectinload(models.Transcription.segments)],
            )
            return row and Transcription.model_validate(row, from_attributes=True)

    async def list_for_user(self, user_id: UUID) -> list[TranscriptionSummary]:
        """De la más reciente a la más antigua, sin segmentos."""
        query = (
            select(models.Transcription)
            .where(models.Transcription.user_id == user_id)
            .order_by(models.Transcription.started_at.desc())
        )
        async with self._session_factory() as db:
            rows = await db.scalars(query)
            return [TranscriptionSummary.model_validate(row, from_attributes=True) for row in rows]

    async def stop_interrupted(self) -> None:
        async with self._session_factory.begin() as db:
            await db.execute(
                update(models.Transcription)
                .where(models.Transcription.status != TranscriptionStatus.STOPPED)
                .values(
                    status=TranscriptionStatus.STOPPED,
                    ended_at=func.coalesce(models.Transcription.ended_at, func.now()),
                )
            )
