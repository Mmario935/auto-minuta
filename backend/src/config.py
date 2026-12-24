from pathlib import Path

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.constants import Environment

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: Environment = Environment.LOCAL
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    # Mismo host que la API (127.0.0.1, no localhost): si no, el navegador no envía la cookie.
    CORS_ORIGINS: list[str] = ["http://127.0.0.1:5173"]

    DATABASE_URL: PostgresDsn

    # Lo que se cambia desde la página de Ajustes. Es de este equipo, no de cada usuario.
    SETTINGS_FILE: Path = BACKEND_DIR / "data" / "settings.json"

    APP_NAME: str = "Auto-Minuta"
    APP_VERSION: str = "0.1.0"


settings = Config()
