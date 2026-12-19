from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from src.models import Base


class AppUser(Base):
    """Usuario de la app. No se llama "user" porque es una palabra reservada en Postgres."""

    __tablename__ = "app_user"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AuthCredential(Base):
    """Contraseña (hasheada) del login propio. Separada de AppUser para poder eliminarla
    al migrar a un proveedor externo sin tocar a los usuarios ni sus transcripciones."""

    __tablename__ = "auth_credential"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    password_hash: Mapped[str]
