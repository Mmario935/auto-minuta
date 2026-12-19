from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Enum, ForeignKey, Index, UniqueConstraint, desc
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models import Base
from src.transcriptions.constants import TranscriptionStatus


class Transcription(Base):
    __tablename__ = "transcription"
    __table_args__ = (
        # Historial: las transcripciones de un usuario, de la más reciente a la más antigua.
        Index("transcription_user_id_started_at_idx", "user_id", desc("started_at")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    title: Mapped[str]
    status: Mapped[TranscriptionStatus] = mapped_column(
        # Texto con un CHECK: agregar un estado es más simple que con un ENUM de Postgres.
        Enum(
            TranscriptionStatus,
            name="status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [status.value for status in statuses],
        )
    )
    language: Mapped[str]
    model: Mapped[str]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    duration_seconds: Mapped[float] = mapped_column(default=0.0)

    segments: Mapped[list["TranscriptionSegment"]] = relationship(
        order_by="TranscriptionSegment.position", passive_deletes=True
    )


class TranscriptionSegment(Base):
    """Una frase de la transcripción, con su tiempo relativo al inicio de la grabación."""

    __tablename__ = "transcription_segment"
    __table_args__ = (UniqueConstraint("transcription_id", "position"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    transcription_id: Mapped[UUID] = mapped_column(
        ForeignKey("transcription.id", ondelete="CASCADE")
    )
    position: Mapped[int]  # orden dentro de la transcripción, desde 0
    start_seconds: Mapped[float]
    end_seconds: Mapped[float]
    text: Mapped[str]
