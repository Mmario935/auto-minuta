from fastapi import APIRouter

from src.auth.router import router as auth_router
from src.preferences.router import router as preferences_router
from src.router import router as app_router
from src.transcriptions.router import router as transcriptions_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(app_router, tags=["app"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(transcriptions_router, prefix="/transcriptions", tags=["transcriptions"])
api_router.include_router(preferences_router, prefix="/settings", tags=["settings"])
