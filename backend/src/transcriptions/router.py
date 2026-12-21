import asyncio
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    Response,
    WebSocket,
    WebSocketDisconnect,
    WebSocketException,
    status,
)

from src.audio.dependencies import get_audio_source
from src.audio.exceptions import InvalidAudioBlock
from src.audio.sources.base import AudioSource
from src.audio.sources.browser import BrowserAudioSource
from src.auth.dependencies import CurrentUser
from src.dependencies import valid_websocket_origin
from src.exceptions import ErrorResponse
from src.transcriptions.dependencies import (
    OwnedTranscription,
    OwnedTranscriptionWs,
    TranscriptionServiceDep,
)
from src.transcriptions.schemas import (
    SegmentMessage,
    StatusData,
    StatusMessage,
    Transcription,
    TranscriptionSummary,
)
from src.transcriptions.service import StreamItem
from src.transcriptions.utils import export_filename, to_markdown
from src.whisper.dependencies import TranscriberDep

# Todas las rutas REST exigen sesión (CurrentUser).
router = APIRouter(responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}})

NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}}
CONFLICT = {status.HTTP_409_CONFLICT: {"model": ErrorResponse}}


@router.post(
    "",
    response_model=Transcription,
    status_code=status.HTTP_201_CREATED,
    summary="Empezar a grabar",
    description="Crea una transcripción y empieza a capturar y transcribir el audio.",
    responses={**CONFLICT, status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse}},
)
async def create_transcription(
    user: CurrentUser,
    service: TranscriptionServiceDep,
    transcriber: TranscriberDep,
    source: Annotated[AudioSource, Depends(get_audio_source)],
) -> Transcription:
    return await service.start(user, source, transcriber)


@router.get(
    "",
    response_model=list[TranscriptionSummary],
    summary="Historial",
    description="Transcripciones del usuario, de la más reciente a la más antigua (sin segmentos).",
)
async def list_transcriptions(
    user: CurrentUser, service: TranscriptionServiceDep
) -> list[TranscriptionSummary]:
    return await service.list_for_user(user.id)


@router.get(
    "/{transcription_id}",
    response_model=Transcription,
    summary="Detalle",
    responses=NOT_FOUND,
)
async def get_transcription(transcription: OwnedTranscription) -> Transcription:
    return transcription


@router.post(
    "/{transcription_id}/pause",
    response_model=Transcription,
    summary="Pausar",
    responses={**NOT_FOUND, **CONFLICT},
)
async def pause_transcription(
    transcription: OwnedTranscription, service: TranscriptionServiceDep
) -> Transcription:
    return await service.pause(transcription)


@router.post(
    "/{transcription_id}/resume",
    response_model=Transcription,
    summary="Reanudar",
    responses={**NOT_FOUND, **CONFLICT},
)
async def resume_transcription(
    transcription: OwnedTranscription, service: TranscriptionServiceDep
) -> Transcription:
    return await service.resume(transcription)


@router.post(
    "/{transcription_id}/stop",
    response_model=Transcription,
    summary="Finalizar",
    description="Transcribe lo que quedaba pendiente, cierra la grabación y la guarda.",
    responses={**NOT_FOUND, **CONFLICT},
)
async def stop_transcription(
    transcription: OwnedTranscription, service: TranscriptionServiceDep
) -> Transcription:
    return await service.stop(transcription)


@router.get(
    "/{transcription_id}/export",
    response_class=Response,
    summary="Descargar en Markdown",
    description="Devuelve la transcripción como archivo .md para descargar.",
    responses={
        status.HTTP_200_OK: {"content": {"text/markdown": {}}},
        **NOT_FOUND,
    },
)
async def export_transcription(transcription: OwnedTranscription) -> Response:
    return Response(
        content=to_markdown(transcription),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{export_filename(transcription)}"'},
    )


@router.websocket("/{transcription_id}/stream")
async def stream_transcription(
    websocket: WebSocket,
    _origin: Annotated[None, Depends(valid_websocket_origin)],
    transcription: OwnedTranscriptionWs,
    service: TranscriptionServiceDep,
) -> None:
    """Envía los segmentos existentes y luego, en vivo, cada segmento y cambio de estado."""
    await websocket.accept()
    segments, current_status, queue = service.subscribe(transcription)
    try:
        for segment in segments:
            await websocket.send_json(SegmentMessage(data=segment).model_dump(mode="json"))
        await websocket.send_json(
            StatusMessage(data=StatusData(status=current_status)).model_dump(mode="json")
        )
        if queue is not None:
            await _pump(websocket, queue)
        await websocket.close()
    except WebSocketDisconnect:
        pass
    finally:
        if queue is not None:
            service.unsubscribe(transcription.id, queue)


@router.websocket("/{transcription_id}/audio")
async def receive_audio(
    websocket: WebSocket,
    _origin: Annotated[None, Depends(valid_websocket_origin)],
    transcription: OwnedTranscriptionWs,
    service: TranscriptionServiceDep,
) -> None:
    """Recibe el audio que captura el navegador (modo browser): bloques PCM int16 a 16 kHz.

    Solo para la grabación en curso. En pausa, lo que llega se descarta.
    """
    source = service.active_source(transcription.id)
    if not isinstance(source, BrowserAudioSource):
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION)
    await websocket.accept()
    while (message := await websocket.receive())["type"] != "websocket.disconnect":
        try:
            source.push(message.get("bytes") or b"")  # un mensaje de texto no es audio
        except InvalidAudioBlock:
            await websocket.close(code=status.WS_1003_UNSUPPORTED_DATA)
            return


async def _pump(websocket: WebSocket, queue: asyncio.Queue[StreamItem]) -> None:
    """Reenvía mensajes hasta que termina la transmisión o el cliente se desconecta."""

    async def send() -> None:
        while (item := await queue.get()) is not None:
            await websocket.send_json(item)

    async def wait_for_disconnect() -> None:
        while (await websocket.receive())["type"] != "websocket.disconnect":
            pass

    tasks = {asyncio.create_task(send()), asyncio.create_task(wait_for_disconnect())}
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    for task in done:
        task.result()  # propaga errores reales
