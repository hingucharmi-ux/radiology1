"""Template model."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, generate_uuid, utc_now
from app.models.user import User


class Template(Base):
    """Report template with JSONB structure defining fields."""

    __tablename__ = "templates"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=generate_uuid,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    structure: Mapped[list | dict] = mapped_column(JSONB, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships
    created_by_user: Mapped["User"] = relationship("User", back_populates="templates")
    reports: Mapped[list["Report"]] = relationship(
        "Report", back_populates="template", cascade="all, delete-orphan"
    )
