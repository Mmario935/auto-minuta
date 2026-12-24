from typing import Annotated

from fastapi import Depends, Request

from src.whisper.client import TranscriberInfo


async def get_transcriber(request: Request) -> TranscriberInfo:
    """El modelo se carga al arrancar o al cambiar los ajustes, y se comparte en toda la app."""
    return request.app.state.engine.transcriber


TranscriberDep = Annotated[TranscriberInfo, Depends(get_transcriber)]
