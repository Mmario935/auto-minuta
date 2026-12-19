from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AUTH_", env_file=".env", extra="ignore")

    # Firma las sesiones: quien la conozca puede entrar como cualquier usuario. Sin valor por
    # defecto a propósito, para que nadie use una clave pública del repositorio.
    JWT_SECRET: SecretStr = Field(min_length=32)
    JWT_ALG: str = "HS256"
    # No se renueva: debe ser bastante más larga que una reunión.
    SESSION_DAYS: int = Field(default=7, ge=1)


auth_settings = AuthConfig()
