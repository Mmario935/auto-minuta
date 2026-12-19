from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_serializer
from sqlalchemy import DateTime, MetaData, Text
from sqlalchemy.orm import DeclarativeBase

POSTGRES_INDEXES_NAMING_CONVENTION = {
    "ix": "%(column_0_label)s_idx",
    "uq": "%(table_name)s_%(column_0_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    """Base de las tablas. Todas las fechas se guardan con zona horaria."""

    metadata = MetaData(naming_convention=POSTGRES_INDEXES_NAMING_CONVENTION)
    type_annotation_map = {datetime: DateTime(timezone=True), str: Text}


class CustomModel(BaseModel):
    """Modelo base de la app: todas las fechas se serializan en ISO 8601 con zona horaria."""

    model_config = ConfigDict(populate_by_name=True)

    @field_serializer("*", when_used="json", check_fields=False)
    def _serialize_datetimes(self, value: Any) -> Any:
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=UTC)
            return value.isoformat()
        return value
