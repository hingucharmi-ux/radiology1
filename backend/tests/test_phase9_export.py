"""Phase 9: PDF export API tests."""

import uuid

import pytest
from fastapi.testclient import TestClient


def _auth_and_report(client: TestClient) -> tuple[str, str]:
    """Register, create template and report, return token and report_id."""
    email = f"phase9_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "Export Tester", "role": "doctor"},
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    tpl = client.post(
        "/api/templates",
        json={
            "name": "Export Template",
            "structure": [{"name": "finding", "type": "text", "required": True}],
        },
        headers=headers,
    )
    assert tpl.status_code == 201
    template_id = tpl.json()["id"]

    rpt = client.post(
        "/api/reports",
        json={
            "template_id": template_id,
            "title": "Export Test Report",
            "content": {"finding": "Test finding.", "impression": "Test impression."},
        },
        headers=headers,
    )
    assert rpt.status_code == 201
    return token, str(rpt.json()["id"])


def test_export_pdf_returns_pdf(client: TestClient) -> None:
    """POST /api/reports/{id}/export returns PDF as attachment."""
    token, report_id = _auth_and_report(client)
    response = client.post(
        f"/api/reports/{report_id}/export",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "attachment" in response.headers.get("content-disposition", "").lower()
    assert response.content.startswith(b"%PDF")


def test_export_pdf_404_for_other_user(client: TestClient) -> None:
    """Export returns 404 for report owned by another user."""
    token1, report_id = _auth_and_report(client)
    # Different user
    reg2 = client.post(
        "/api/auth/register",
        json={
            "email": f"other_{uuid.uuid4().hex[:8]}@example.com",
            "password": "pass123",
            "name": "Other",
            "role": "doctor",
        },
    )
    token2 = reg2.json()["access_token"]
    response = client.post(
        f"/api/reports/{report_id}/export",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert response.status_code == 404


def test_export_pdf_401_without_token(client: TestClient) -> None:
    """Export returns 401 without Authorization."""
    _, report_id = _auth_and_report(client)
    response = client.post(f"/api/reports/{report_id}/export")
    assert response.status_code == 401
