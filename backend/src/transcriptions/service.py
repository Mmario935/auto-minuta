import asyncio
import logging
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from src.audio.sources.base import AudioSource
from src.audio.vad import SpeechDetector, detect_speech
from src.auth.schemas import User
from src.exceptions import AppError
from src.transcriptions.constants import TranscriptionStatus
from src.transcriptions.exceptions import (
    InvalidTranscriptionState,
    RecordingInProgress,
    SettingsBeingApplied,
)
from src.transcriptions.pipelines import PipelineFactory
from src.transcriptions.pipelines.base import TranscriptionPipeline
from src.transcriptions.schemas import (
    ErrorData,
    ErrorMessage,
    PartialData,
    PartialMessage,
    SegmentMessage,
    StatusData,
    StatusMessage,
    Transcription,
    TranscriptionSegment,
    TranscriptionSummary,
)
from src.transcriptions.storage import TranscriptionStore
from src.whisper.client import TranscriberInfo, WhisperSegment

logger = logging.getLogger(__name__)

# Lo que recibe cada suscriptor del WebSocket. None indica que la transmisión terminó.
StreamItem = dict | None


class TranscriptionService:
    """Lógica de negocio de las transcripciones.

    Mantiene la grabación activa (solo una a la vez: un micrófono, un usuario), coordina el
    pipeline, persiste los cambios y reparte los mensajes en vivo a los WebSockets suscritos.
    Todos sus métodos corren en el event loop; el pipeline le habla mediante call_soon_threadsafe.
    """

    def __init__(
        self,
        store: TranscriptionStore,
        pipeline_factory: PipelineFactory,
        speech_detector: SpeechDetector = detect_speech,
    ) -> None:
        self._store = store
        self._pipeline_factory = pipeline_factory
        self._speech_detector = speech_detector
        self._active: Transcription | None = None
        self._pipeline: TranscriptionPipeline | None = None
        self._source: AudioSource | None = None
        self._subscribers: dict[UUID, set[asyncio.Queue[StreamItem]]] = defaultdict(set)
        self._control_lock = asyncio.Lock()
        self._save_lock = asyncio.Lock()
        self._reconfiguring = False
        self._background_tasks: set[asyncio.Task] = set()

    # --- Lectura ---

    async def get(self, transcription_id: UUID) -> Transcription | None:
        if self._active is not None and self._active.id == transcription_id:
            return self._active
        return await self._store.get(transcription_id)

    async def list_for_user(self, user_id: UUID) -> list[TranscriptionSummary]:
        transcriptions = await self._store.list_for_user(user_id)
        active = self._active
        if active is None or active.user_id != user_id:
            return transcriptions
        # La versión en memoria está más al día, y la grabación en curso es la más reciente.
        return [active, *(t for t in transcriptions if t.id != active.id)]

    # --- Control de la grabación ---

    async def start(
        self, user: User, source: AudioSource, transcriber: TranscriberInfo
    ) -> Transcription:
        # Cargar un modelo puede tardar minutos (si hay que descargarlo): no se deja esperando.
        if self._reconfiguring:
            raise SettingsBeingApplied()
        async with self._control_lock:
            if self._active is not None:
                raise RecordingInProgress()

            now = datetime.now(UTC)
            transcription = Transcription(
                id=uuid4(),
                user_id=user.id,
                title=f"Reunión {now.astimezone():%d-%m-%Y %H:%M}",
                status=TranscriptionStatus.RECORDING,
                language=transcriber.language,
                model=transcriber.model_name,
                started_at=now,
            )
            loop = asyncio.get_running_loop()
            pipeline = self._pipeline_factory(
                source=source,
                transcriber=transcriber,
                speech_detector=self._speech_detector,
                on_segments=lambda segments, processed: loop.call_soon_threadsafe(
                    self._handle_segments, transcription.id, segments, processed
                ),
                on_partial=lambda text: loop.call_soon_threadsafe(
                    self._handle_partial, transcription.id, text
                ),
                on_error=lambda exc: loop.call_soon_threadsafe(
                    self._handle_pipeline_error, transcription.id, exc
                ),
            )
            await asyncio.to_thread(pipeline.start)  # abre los dispositivos de audio

            self._active, self._pipeline, self._source = transcription, pipeline, source
            try:
                async with self._save_lock:
                    await self._store.create(transcription)
            except Exception:
                # Sin registro en la base no hay dónde guardar: se deja de grabar.
                self._active, self._pipeline, self._source = None, None, None
                await asyncio.to_thread(pipeline.stop)
                raise
            logger.info("Grabación iniciada: %s", transcription.id)
            return transcription

    async def pause(self, transcription: Transcription) -> Transcription:
        async with self._control_lock:
            pipeline = self._require_active(transcription, TranscriptionStatus.RECORDING)
            await asyncio.to_thread(pipeline.pause)
            return await self._set_status(transcription, TranscriptionStatus.PAUSED)

    async def resume(self, transcription: Transcription) -> Transcription:
        async with self._control_lock:
            pipeline = self._require_active(transcription, TranscriptionStatus.PAUSED)
            await asyncio.to_thread(pipeline.resume)
            return await self._set_status(transcription, TranscriptionStatus.RECORDING)

    async def stop(self, transcription: Transcription) -> Transcription:
        async with self._control_lock:
            pipeline = self._require_active(
                transcription, TranscriptionStatus.RECORDING, TranscriptionStatus.PAUSED
            )
            # Espera a que se transcriba lo que quedaba en el buffer (puede tardar unos segundos).
            await asyncio.to_thread(pipeline.stop)
            return await self._finalize(transcription)

    def active_source(self, transcription_id: UUID) -> AudioSource | None:
        """Fuente de audio de la grabación en curso, si es esa transcripción."""
        return self._source if self._is_active(transcription_id) else None

    @asynccontextmanager
    async def reconfiguring(self) -> AsyncIterator[None]:
        """Mientras dura, no se puede grabar. Falla si ya hay una grabación en curso."""
        if self._reconfiguring:
            raise SettingsBeingApplied()
        self._reconfiguring = True
        try:
            async with self._control_lock:
                if self._active is not None:
                    raise RecordingInProgress()
                yield
        finally:
            self._reconfiguring = False

    def use_pipeline_factory(self, pipeline_factory: PipelineFactory) -> None:
        """Mecanismo de las próximas grabaciones. Solo dentro de `reconfiguring()`."""
        self._pipeline_factory = pipeline_factory

    async def recover_interrupted(self) -> None:
        """Al arrancar, cierra las transcripciones que quedaron abiertas (p. ej. por un corte)."""
        await self._store.stop_interrupted()

    async def shutdown(self) -> None:
        if self._active is not None:
            await self.stop(self._active)

    # --- Suscripciones del WebSocket ---

    def subscribe(
        self, transcription: Transcription
    ) -> tuple[list[TranscriptionSegment], TranscriptionStatus, asyncio.Queue[StreamItem] | None]:
        """Devuelve los segmentos actuales, el estado y una cola para lo que llegue después.

        Si la transcripción ya terminó no hay cola. Es síncrono a propósito: entre la foto de
        los segmentos y la suscripción no puede colarse ningún segmento nuevo.
        """
        current = self._active if self._is_active(transcription.id) else transcription
        segments = list(current.segments)
        if current.status == TranscriptionStatus.STOPPED:
            return segments, current.status, None
        queue: asyncio.Queue[StreamItem] = asyncio.Queue()
        self._subscribers[current.id].add(queue)
        return segments, current.status, queue

    def unsubscribe(self, transcription_id: UUID, queue: asyncio.Queue[StreamItem]) -> None:
        self._subscribers[transcription_id].discard(queue)
        if not self._subscribers[transcription_id]:
            del self._subscribers[transcription_id]

    # --- Internos ---

    def _is_active(self, transcription_id: UUID) -> bool:
        return self._active is not None and self._active.id == transcription_id

    def _require_active(
        self, transcription: Transcription, *allowed: TranscriptionStatus
    ) -> TranscriptionPipeline:
        if (
            not self._is_active(transcription.id)
            or self._pipeline is None
            or self._active.status not in allowed
        ):
            raise InvalidTranscriptionState()
        return self._pipeline

    async def _set_status(
        self, transcription: Transcription, status: TranscriptionStatus
    ) -> Transcription:
        transcription.status = status
        await self._save(transcription)
        self._broadcast(transcription.id, StatusMessage(data=StatusData(status=status)))
        return transcription

    async def _finalize(self, transcription: Transcription) -> Transcription:
        # Deja correr los segmentos finales que el pipeline encoló justo antes de terminar.
        await asyncio.sleep(0)
        transcription.status = TranscriptionStatus.STOPPED
        transcription.ended_at = datetime.now(UTC)
        self._active, self._pipeline, self._source = None, None, None
        await self._save(transcription)
        self._broadcast(
            transcription.id, StatusMessage(data=StatusData(status=TranscriptionStatus.STOPPED))
        )
        self._close_stream(transcription.id)
        logger.info("Grabación finalizada: %s", transcription.id)
        return transcription

    def _handle_segments(
        self, transcription_id: UUID, segments: list[WhisperSegment], processed_seconds: float
    ) -> None:
        if not self._is_active(transcription_id):
            return
        transcription = self._active
        for segment in segments:
            stored = TranscriptionSegment(
                id=uuid4(),
                start_seconds=round(segment.start_seconds, 2),
                end_seconds=round(segment.end_seconds, 2),
                text=segment.text,
            )
            transcription.segments.append(stored)
            self._broadcast(transcription_id, SegmentMessage(data=stored))
        transcription.duration_seconds = round(processed_seconds, 2)
        self._run_in_background(self._save(transcription))

    def _handle_partial(self, transcription_id: UUID, text: str) -> None:
        if self._is_active(transcription_id):
            self._broadcast(transcription_id, PartialMessage(data=PartialData(text=text)))

    def _handle_pipeline_error(self, transcription_id: UUID, exc: Exception) -> None:
        if not self._is_active(transcription_id):
            return
        if isinstance(exc, AppError):
            code, message = exc.code, exc.message
        else:
            code, message = "TRANSCRIPTION_ERROR", "Falló la transcripción."
        logger.error("Error en la grabación %s: %r", transcription_id, exc)
        self._broadcast(transcription_id, ErrorMessage(data=ErrorData(code=code, message=message)))
        self._run_in_background(self._stop_after_error(transcription_id))

    async def _stop_after_error(self, transcription_id: UUID) -> None:
        async with self._control_lock:
            if not self._is_active(transcription_id) or self._pipeline is None:
                return
            await asyncio.to_thread(self._pipeline.stop)
            await self._finalize(self._active)

    def _broadcast(self, transcription_id: UUID, message) -> None:
        payload = message.model_dump(mode="json")
        for queue in self._subscribers.get(transcription_id, ()):
            queue.put_nowait(payload)

    def _close_stream(self, transcription_id: UUID) -> None:
        for queue in self._subscribers.get(transcription_id, ()):
            queue.put_nowait(None)

    async def _save(self, transcription: Transcription) -> None:
        async with self._save_lock:  # de a un guardado: cada uno agrega lo que falta
            await self._store.save(transcription)

    def _run_in_background(self, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        self._background_tasks.add(task)
        task.add_done_callback(self._on_background_done)

    def _on_background_done(self, task: asyncio.Task) -> None:
        self._background_tasks.discard(task)
        if not task.cancelled() and (exc := task.exception()):
            logger.error("Falló una tarea en segundo plano", exc_info=exc)
