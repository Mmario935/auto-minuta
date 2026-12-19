from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from src.models import CustomModel


class User(CustomModel):
    id: UUID
    username: str


class Credentials(CustomModel):
    # En minúsculas: "Ana" y "ana" son el mismo usuario.
    username: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            to_lower=True,
            min_length=3,
            max_length=30,
            pattern=r"^[A-Za-z0-9_.-]+$",
        ),
    ]
    password: str = Field(min_length=8, max_length=128)
