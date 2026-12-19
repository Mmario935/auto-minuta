from uuid import UUID

from src.models import CustomModel


class User(CustomModel):
    id: UUID
    username: str
