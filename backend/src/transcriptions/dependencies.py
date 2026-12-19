from typing import Annotated
from uuid import UUID

from fastapi import Depends, WebSocketException, status
from starlette.requests import HTTPConnection

from src.auth.dependencies import CurrentUser, CurrentUserWs
from src.transcriptions.exceptions import TranscriptionNotFound
from src.transcriptions.schemas import Transcription
from src.transcriptions.service import TranscriptionService


async def get_transcription_service(connection: HTTPConnection) -> TranscriptionService:
    return connection.app.state.transcription_service


TranscriptionServiceDep = Annotated[TranscriptionService, Depends(get_transcription_service)]


async def valid_owned_transcription(
    transcription_id: UUID, user: CurrentUser, service: TranscriptionServiceDep
) -> Transcription:
    """La transcripción existe y pertenece al usuario. Si no, 404 (no se revela si existe)."""
    transcription = await service.get(transcription_id)
    if transcription is None or transcription.user_id != user.id:
        raise TranscriptionNotFound()
    return transcription


async def valid_owned_transcription_ws(
    transcription_id: UUID, user: CurrentUserWs, service: TranscriptionServiceDep
) -> Transcription:
    """Igual que valid_owned_transcription, pero cierra el WebSocket en vez de responder 404."""
    try:
        return await valid_owned_transcription(transcription_id, user, service)
    except TranscriptionNotFound as exc:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION) from exc


OwnedTranscription = Annotated[Transcription, Depends(valid_owned_transcription)]
OwnedTranscriptionWs = Annotated[Transcription, Depends(valid_owned_transcription_ws)]
