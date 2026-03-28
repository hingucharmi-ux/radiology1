"""Pydantic schemas for reports API."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReportCreate(BaseModel):
    """Request body for creating a report."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "template_id": "00000000-0000-0000-0000-000000000000",
                "title": "Chest CT — 2025-03-11",
                "content": {"finding": "No acute findings."},
            }
        }
    )

    template_id: UUID = Field(..., description="ID of the template to use (must exist and belong to you)")
    title: str = Field(..., min_length=1, max_length=255)
    content: dict[str, Any] = Field(
        default_factory=dict,
        description="Template field values (JSONB). Can be empty initially.",
    )


class ReportUpdate(BaseModel):
    """Request body for updating a report (all fields optional)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "Chest CT — updated",
                "content": {"finding": "Stable nodule."},
                "status": "draft",
            }
        }
    )

    title: str | None = Field(None, min_length=1, max_length=255)
    content: dict[str, Any] | None = None
    raw_transcription: str | None = None
    audio_file_url: str | None = Field(None, max_length=512)
    status: str | None = Field(None, max_length=50)


class PopulateRequest(BaseModel):
    """Request body for populate endpoint (Phase 8)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "text": "The lungs are clear. No pleural effusion. Impression: Normal chest radiograph.",
            }
        }
    )

    text: str = Field(..., min_length=1, description="Transcript text to extract values from")


class ReportResponse(BaseModel):
    """Report in API response."""

    id: UUID
    user_id: UUID
    template_id: UUID
    title: str
    content: dict[str, Any]
    raw_transcription: str | None
    audio_file_url: str | None
    impression: str | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportListResponse(BaseModel):
    """Paginated list of reports."""

    items: list[ReportResponse]
    total: int
    page: int
    page_size: int
