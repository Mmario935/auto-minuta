import asyncio
import logging

from fastapi import APIRouter, Depends, Request, status

from src.auth.dependencies import get_current_user
from src.exceptions import ErrorResponse
from src.preferences.dependencies import (
    AudioDevicesDep,
    EngineDep,
    require_editable,
    settings_are_editable,
)
from src.preferences.exceptions import EngineLoadFailed
from src.preferences.schemas import AppSettingsUpdate, EngineInfo, GpuInfo, SettingsResponse
from src.preferences.service import (
    DEFAULT_SETTINGS,
    apply_settings,
    current_settings,
    needs_new_engine,
    save_settings,
)
from src.transcriptions import engine as engines
from src.transcriptions.dependencies import TranscriptionServiceDep
from src.transcriptions.engine import Engine
from src.whisper.cuda import detect_gpu

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(get_current_user)])


async def _describe(engine: Engine, devices) -> SettingsResponse:
    gpu = await asyncio.to_thread(detect_gpu)
    return SettingsResponse(
        editable=settings_are_editable(),
        values=current_settings(),
        defaults=DEFAULT_SETTINGS,
        engine=EngineInfo(
            model=engine.transcriber.model_name,
            device=engine.transcriber.device,
            mechanism=engine.mechanism,
            warning=engine.warning,
        ),
        gpu=GpuInfo(name=gpu.name, memory_mb=gpu.memory_mb) if gpu else None,
        output_devices=devices.outputs,
        input_devices=devices.inputs,
    )


@router.get("", response_model=SettingsResponse, summary="Ajustes")
async def get_settings(engine: EngineDep, devices: AudioDevicesDep) -> SettingsResponse:
    return await _describe(engine, devices)


@router.put(
    "",
    response_model=SettingsResponse,
    summary="Cambiar los ajustes",
    description="Los guarda y, si hace falta, recarga el modelo (la primera vez lo descarga).",
    dependencies=[Depends(require_editable)],
    responses={
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def update_settings(
    values: AppSettingsUpdate,
    request: Request,
    service: TranscriptionServiceDep,
    devices: AudioDevicesDep,
) -> SettingsResponse:
    state = request.app.state
    async with service.reconfiguring():
        previous = current_settings()
        apply_settings(values)
        if needs_new_engine(previous, values):
            # Se libera antes de cargar el otro: juntos podrían no caber en la GPU.
            await asyncio.to_thread(state.engine.transcriber.close)
            try:
                state.engine = await asyncio.to_thread(engines.load_engine)
            except Exception as exc:
                logger.exception("No se pudo cargar el motor con los ajustes nuevos")
                apply_settings(previous)
                state.engine = await asyncio.to_thread(engines.load_engine)
                raise EngineLoadFailed() from exc
            finally:
                service.use_pipeline_factory(state.engine.pipeline_factory)
        await asyncio.to_thread(save_settings, values)
    return await _describe(state.engine, devices)
