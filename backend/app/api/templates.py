"""Templates CRUD API."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.template import Template
from app.models.user import User
from app.schemas.template import TemplateCreate, TemplateResponse, TemplateUpdate

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.get("", response_model=list[TemplateResponse])
async def list_templates(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_only: bool = True,
) -> list[TemplateResponse]:
    """
    List templates. By default returns only templates created by current user.
    Set active_only=false to include inactive templates.
    """
    query = select(Template).where(Template.created_by == current_user.id)
    if active_only:
        query = query.where(Template.is_active == True)
    query = query.order_by(Template.updated_at.desc())
    result = await db.execute(query)
    templates = result.scalars().all()

    return [
        TemplateResponse(
            id=t.id,
            name=t.name,
            structure=t.structure if isinstance(t.structure, (list, dict)) else [],
            created_by=t.created_by,
            is_active=t.is_active,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in templates
    ]


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TemplateResponse:
    """Get a single template by ID."""
    result = await db.execute(
        select(Template).where(
            Template.id == template_id,
            Template.created_by == current_user.id,
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        )
    return TemplateResponse.model_validate(template)


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    body: TemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TemplateResponse:
    """Create a new template."""
    template = Template(
        name=body.name,
        structure=body.structure,
        created_by=current_user.id,
        is_active=body.is_active,
    )
    db.add(template)
    await db.flush()
    await db.refresh(template)
    return TemplateResponse.model_validate(template)


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: UUID,
    body: TemplateUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TemplateResponse:
    """Update a template."""
    result = await db.execute(
        select(Template).where(
            Template.id == template_id,
            Template.created_by == current_user.id,
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        )

    if body.name is not None:
        template.name = body.name
    if body.structure is not None:
        template.structure = body.structure
    if body.is_active is not None:
        template.is_active = body.is_active

    await db.flush()
    await db.refresh(template)
    return TemplateResponse.model_validate(template)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """
    Delete a template (hard delete).
    Reports linked to this template may be affected (cascade depends on FK config).
    """
    result = await db.execute(
        select(Template).where(
            Template.id == template_id,
            Template.created_by == current_user.id,
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        )
    await db.delete(template)
