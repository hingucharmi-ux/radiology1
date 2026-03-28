"""Report model."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, desc
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, generate_uuid, utc_now
from app.models.template import Template
from app.models.user import User


class Report(Base):
    """Radiology report with template linkage and JSONB content."""

    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=generate_uuid,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    raw_transcription: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_file_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    impression: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="reports")
    template: Mapped["Template"] = relationship("Template", back_populates="reports")

    __table_args__ = (
        Index("idx_reports_user_created", "user_id", desc("created_at")),
        Index("idx_reports_template", "template_id"),
        Index("idx_reports_status", "status"),
        # FTS index on content - created in migration via raw SQL (GIN on to_tsvector)
    )
