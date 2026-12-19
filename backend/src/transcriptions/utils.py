from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.transcriptions.schemas import Transcription


def format_timestamp(seconds: float) -> str:
    """12.3 → '00:12'; 3725 → '1:02:05'."""
    hours, remainder = divmod(int(seconds), 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{int(seconds)} s"
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def to_markdown(transcription: "Transcription") -> str:
    started = transcription.started_at.astimezone()
    lines = [
        f"# {transcription.title}",
        "",
        f"- **Inicio:** {started:%d-%m-%Y %H:%M}",
        f"- **Duración:** {format_duration(transcription.duration_seconds)}",
        f"- **Modelo:** {transcription.model} ({transcription.language})",
        "",
        "---",
        "",
    ]
    for segment in transcription.segments:
        lines += [f"**[{format_timestamp(segment.start_seconds)}]** {segment.text}", ""]
    if not transcription.segments:
        lines += ["_Sin contenido transcrito._", ""]
    return "\n".join(lines)


def export_filename(transcription: "Transcription") -> str:
    return f"minuta-{transcription.started_at.astimezone():%Y-%m-%d-%H%M}.md"
