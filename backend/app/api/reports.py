"""Reports CRUD API with pagination and user ownership enforcement."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.report import Report
from app.models.template import Template
from app.models.user import User
from app.config import get_settings
from app.schemas.report import (
    PopulateRequest,
    ReportCreate,
    ReportListResponse,
    ReportResponse,
    ReportUpdate,
)

router = APIRouter(prefix="/reports", tags=["Reports"])


async def _ensure_template_access(db: AsyncSession, template_id: UUID, user_id: UUID) -> Template:
    """Verify template exists and belongs to user. Raise 404 if not."""
    result = await db.execute(
        select(Template).where(
            Template.id == template_id,
            Template.created_by == user_id,
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        )
    return template


@router.get("", response_model=ReportListResponse)
async def list_reports(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
) -> ReportListResponse:
    """
    List reports for current user with pagination.
    Users see only their own reports (user ownership enforced).
    """
    base_query = select(Report).where(Report.user_id == current_user.id)
    if status_filter:
        base_query = base_query.where(Report.status == status_filter)
    base_query = base_query.order_by(Report.created_at.desc())

    # Count total (same filters, no order needed)
    count_stmt = select(func.count()).select_from(Report).where(Report.user_id == current_user.id)
    if status_filter:
        count_stmt = count_stmt.where(Report.status == status_filter)
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    # Paginate
    offset = (page - 1) * page_size
    query = base_query.offset(offset).limit(page_size)
    result = await db.execute(query)
    reports = result.scalars().all()

    items = [
        ReportResponse(
            id=r.id,
            user_id=r.user_id,
            template_id=r.template_id,
            title=r.title,
            content=r.content or {},
            raw_transcription=r.raw_transcription,
            audio_file_url=r.audio_file_url,
            impression=r.impression,
            status=r.status,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in reports
    ]

    return ReportListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    """Get a single report by ID. Returns 404 if not found or not owned by user."""
    result = await db.execute(
        select(Report).where(
            Report.id == report_id,
            Report.user_id == current_user.id,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    return ReportResponse.model_validate(report)


@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    body: ReportCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    """Create a new report. Template must belong to current user."""
    # Ensure user has access to the template
    await _ensure_template_access(db, body.template_id, current_user.id)

    report = Report(
        user_id=current_user.id,
        template_id=body.template_id,
        title=body.title,
        content=body.content,
    )
    db.add(report)
    await db.flush()
    await db.refresh(report)
    return ReportResponse.model_validate(report)


@router.put("/{report_id}", response_model=ReportResponse)
async def update_report(
    report_id: UUID,
    body: ReportUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    """Update a report. Only owner can update."""
    result = await db.execute(
        select(Report).where(
            Report.id == report_id,
            Report.user_id == current_user.id,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )

    # If template_id is being changed, validate access (ReportUpdate doesn't include template_id - architecture keeps it fixed)
    if body.title is not None:
        report.title = body.title
    if body.content is not None:
        report.content = body.content
    if body.raw_transcription is not None:
        report.raw_transcription = body.raw_transcription
    if body.audio_file_url is not None:
        report.audio_file_url = body.audio_file_url
    if body.status is not None:
        report.status = body.status

    await db.flush()
    await db.refresh(report)
    return ReportResponse.model_validate(report)


async def _get_report_with_template(
    db: AsyncSession, report_id: UUID, user_id: UUID
) -> tuple[Report, Template]:
    """Get report and its template, or raise 404."""
    result = await db.execute(
        select(Report, Template)
        .join(Template, Report.template_id == Template.id)
        .where(Report.id == report_id, Report.user_id == user_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    return row[0], row[1]


@router.post("/{report_id}/populate", response_model=ReportResponse)
async def populate_report(
    report_id: UUID,
    body: PopulateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    """
    Use Gemini to extract template field values from transcript/text and merge into report.
    Requires GCP_PROJECT_ID and Vertex AI API.
    """
    from app.ai.gemini import populate_from_transcript

    settings = get_settings()
    if not settings.GCP_PROJECT_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vertex AI not configured (GCP_PROJECT_ID required)",
        )

    report, template = await _get_report_with_template(db, report_id, current_user.id)
    structure = template.structure
    if isinstance(structure, dict):
        structure = structure.get("fields", []) if isinstance(structure.get("fields"), list) else []
    if not isinstance(structure, list):
        structure = []

    try:
        extracted = await populate_from_transcript(
            project_id=settings.GCP_PROJECT_ID,
            location=settings.GCP_LOCATION,
            template_structure=structure,
            transcript=body.text,
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(e),
        ) from e

    # Merge into report.content (preserve existing, overlay extracted)
    merged = dict(report.content or {})
    for k, v in extracted.items():
        if isinstance(v, str) or v is None:
            merged[k] = v
        else:
            merged[k] = str(v)
    report.content = merged
    report.raw_transcription = body.text
    await db.flush()
    await db.refresh(report)
    return ReportResponse.model_validate(report)


@router.post("/{report_id}/generate-impression", response_model=ReportResponse)
async def generate_report_impression(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    """
    Use Gemini to generate radiology impression from report findings.
    Uses report.content (e.g. finding, impression fields) or raw_transcription.
    """
    from app.ai.gemini import generate_impression

    settings = get_settings()
    if not settings.GCP_PROJECT_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vertex AI not configured (GCP_PROJECT_ID required)",
        )

    report, _ = await _get_report_with_template(db, report_id, current_user.id)
    content = report.content or {}
    # Build findings text from content fields or raw_transcription
    parts = []
    for k, v in content.items():
        if v and isinstance(v, str):
            parts.append(f"{k}: {v}")
    findings = "\n".join(parts) if parts else (report.raw_transcription or "")
    if not findings.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No findings or transcription to generate impression from",
        )

    try:
        impression = await generate_impression(
            project_id=settings.GCP_PROJECT_ID,
            location=settings.GCP_LOCATION,
            findings=findings,
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(e),
        ) from e

    report.impression = impression
    await db.flush()
    await db.refresh(report)
    return ReportResponse.model_validate(report)


@router.post("/{report_id}/export")
async def export_report_pdf(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    save_to_bucket: bool = Query(False, description="Also store PDF in GCS bucket"),
):
    """
    Generate PDF from report and return as download.
    Set save_to_bucket=true to also store in GCS (requires CLOUD_STORAGE_BUCKET_REPORTS).
    """
    from fastapi.responses import Response

    from app.services.pdf import build_report_pdf

    result = await db.execute(
        select(Report, Template)
        .join(Template, Report.template_id == Template.id)
        .where(Report.id == report_id, Report.user_id == current_user.id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    report, template = row[0], row[1]

    pdf_bytes = build_report_pdf(
        title=report.title,
        content=report.content or {},
        raw_transcription=report.raw_transcription,
        impression=report.impression,
        template_name=template.name,
    )

    if save_to_bucket:
        settings = get_settings()
        if settings.CLOUD_STORAGE_BUCKET_REPORTS:
            try:
                from app.services.storage import upload_pdf_to_gcs

                upload_pdf_to_gcs(
                    bucket_name=settings.CLOUD_STORAGE_BUCKET_REPORTS,
                    pdf_bytes=pdf_bytes,
                    report_id=str(report.id),
                )
            except RuntimeError:
                pass  # Continue to return PDF even if upload fails

    filename = f"report-{report.id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete a report. Only owner can delete."""
    result = await db.execute(
        select(Report).where(
            Report.id == report_id,
            Report.user_id == current_user.id,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    await db.delete(report)
