from datetime import UTC, datetime
from uuid import uuid4

from src.transcriptions.constants import TranscriptionStatus
from src.transcriptions.schemas import Transcription, TranscriptionSegment
from src.transcriptions.utils import (
    format_duration,
    format_timestamp,
    to_markdown,
)


def _transcription(segments: list[tuple[float, str]], duration: float) -> Transcription:
    return Transcription(
        id=uuid4(),
        user_id="local",
        title="Reunión 11-12-2026 10:30",
        status=TranscriptionStatus.STOPPED,
        language="es",
        model="small",
        started_at=datetime(2026, 12, 11, 13, 30, tzinfo=UTC),
        duration_seconds=duration,
        segments=[
            TranscriptionSegment(id=uuid4(), start_seconds=start, end_seconds=start + 1, text=text)
            for start, text in segments
        ],
    )


def test_format_timestamp() -> None:
    assert format_timestamp(4.9) == "00:04"
    assert format_timestamp(125) == "02:05"
    assert format_timestamp(3725) == "1:02:05"


def test_format_duration() -> None:
    assert format_duration(42) == "42 s"
    assert format_duration(35 * 60 + 12) == "35 min"
    assert format_duration(95 * 60) == "1 h 35 min"


def test_to_markdown() -> None:
    markdown = to_markdown(
        _transcription([(0.0, "Hola, ¿me escuchan?"), (4.2, "Sí, partamos.")], duration=2100)
    )

    assert markdown.startswith("# Reunión 11-12-2026 10:30\n")
    assert "- **Duración:** 35 min" in markdown
    assert "- **Modelo:** small (es)" in markdown
    assert "**[00:00]** Hola, ¿me escuchan?" in markdown
    assert "**[00:04]** Sí, partamos." in markdown


def test_to_markdown_without_segments() -> None:
    assert "_Sin contenido transcrito._" in to_markdown(_transcription([], duration=0))
