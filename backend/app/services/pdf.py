"""PDF report generation using ReportLab."""

import io
from datetime import datetime
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_report_pdf(
    title: str,
    content: dict[str, Any],
    raw_transcription: str | None = None,
    impression: str | None = None,
    template_name: str | None = None,
) -> bytes:
    """
    Build a PDF from report data.
    Returns PDF as bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
    )
    heading_style = styles["Heading2"]
    body_style = styles["Normal"]

    elements = []

    # Title and metadata
    elements.append(Paragraph(title or "Radiology Report", title_style))
    elements.append(Spacer(1, 0.25 * inch))
    meta = []
    if template_name:
        meta.append(f"Template: {template_name}")
    meta.append(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    elements.append(Paragraph("<br/>".join(meta), body_style))
    elements.append(Spacer(1, 0.5 * inch))

    # Content fields
    if content:
        elements.append(Paragraph("Findings", heading_style))
        elements.append(Spacer(1, 0.1 * inch))
        for field_name, value in content.items():
            if value is not None and str(value).strip():
                label = field_name.replace("_", " ").title()
                elements.append(Paragraph(f"<b>{label}:</b>", body_style))
                elements.append(Paragraph(str(value).replace("\n", "<br/>"), body_style))
                elements.append(Spacer(1, 0.15 * inch))
        elements.append(Spacer(1, 0.25 * inch))

    # Impression
    if impression:
        elements.append(Paragraph("Impression", heading_style))
        elements.append(Spacer(1, 0.1 * inch))
        elements.append(Paragraph(impression.replace("\n", "<br/>"), body_style))
        elements.append(Spacer(1, 0.25 * inch))

    # Raw transcription (optional, collapsed)
    if raw_transcription and raw_transcription.strip():
        elements.append(Paragraph("Raw Transcription", heading_style))
        elements.append(Spacer(1, 0.1 * inch))
        elements.append(Paragraph(raw_transcription.replace("\n", "<br/>"), body_style))

    doc.build(elements)
    return buffer.getvalue()
