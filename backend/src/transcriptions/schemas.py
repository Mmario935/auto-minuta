from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from src.models import CustomModel
from src.transcriptions.constants import StreamMessageType, TranscriptionStatus


class TranscriptionSegment(CustomModel):
    id: UUID
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    text: str


class TranscriptionSummary(CustomModel):
    id: UUID
    user_id: UUID
    title: str
    status: TranscriptionStatus
    language: str
    model: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: float = 0.0


class Transcription(TranscriptionSummary):
    segments: list[TranscriptionSegment] = []


# --- Mensajes del WebSocket (servidor → cliente) ---


class StatusData(CustomModel):
    status: TranscriptionStatus


class ErrorData(CustomModel):
    code: str
    message: str


class PartialData(CustomModel):
    """Texto en curso. Cada mensaje reemplaza al anterior; lo final llega como segmento."""

    text: str


class PartialMessage(CustomModel):
    type: Literal[StreamMessageType.PARTIAL] = StreamMessageType.PARTIAL
    data: PartialData


class SegmentMessage(CustomModel):
    type: Literal[StreamMessageType.SEGMENT] = StreamMessageType.SEGMENT
    data: TranscriptionSegment


class StatusMessage(CustomModel):
    type: Literal[StreamMessageType.STATUS] = StreamMessageType.STATUS
    data: StatusData


class ErrorMessage(CustomModel):
    type: Literal[StreamMessageType.ERROR] = StreamMessageType.ERROR
    data: ErrorData
