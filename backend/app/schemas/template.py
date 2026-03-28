"""Pydantic schemas for templates API."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TemplateFieldDefinition(BaseModel):
    """Single field in template structure."""

    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(default="text", max_length=50)
    required: bool = Field(default=False)


class TemplateCreate(BaseModel):
    """Request body for creating a template."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "CT Chest — Standard",
                "structure": [
                    {"name": "finding", "type": "text", "required": True},
                    {"name": "impression", "type": "text", "required": False},
                ],
                "is_active": True,
            }
        }
    )

    name: str = Field(..., min_length=1, max_length=255)
    structure: list[dict[str, Any]] = Field(
        ...,
        description="List of field definitions, e.g. [{'name':'finding','type':'text','required':true}]",
    )
    is_active: bool = Field(default=True)


class TemplateUpdate(BaseModel):
    """Request body for updating a template (all fields optional)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "CT Chest — Standard (updated)",
                "structure": [
                    {"name": "finding", "type": "text", "required": True},
                    {"name": "impression", "type": "text", "required": False},
                ],
                "is_active": True,
            }
        }
    )

    name: str | None = Field(None, min_length=1, max_length=255)
    structure: list[dict[str, Any]] | None = None
    is_active: bool | None = None


class TemplateResponse(BaseModel):
    """Template in API response."""

    id: UUID
    name: str
    structure: list[dict[str, Any]] | dict[str, Any]
    created_by: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
