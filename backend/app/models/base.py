"""Base model and common columns."""

import uuid
from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all models."""

    type_annotation_map = {
        uuid.UUID: UUID(as_uuid=True),
    }


def generate_uuid() -> uuid.UUID:
    """Generate a new UUID for primary keys."""
    return uuid.uuid4()


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
