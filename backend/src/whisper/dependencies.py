from typing import Annotated

from fastapi import Depends, Request

from src.whisper.client import TranscriberInfo


async def get_transcriber(request: Request) -> TranscriberInfo:
    """El modelo se carga una sola vez en el lifespan y se comparte en toda la app."""
    return request.app.state.transcriber


TranscriberDep = Annotated[TranscriberInfo, Depends(get_transcriber)]
