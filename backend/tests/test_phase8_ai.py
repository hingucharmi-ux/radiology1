"""Phase 8: AI populate and generate-impression API tests."""

import uuid

import pytest
from fastapi.testclient import TestClient


def _auth_and_report(client: TestClient) -> tuple[str, str]:
    """Register, create template and report, return token and report_id."""
    email = f"phase8_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "AI Tester", "role": "doctor"},
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    tpl = client.post(
        "/api/templates",
        json={
            "name": "CT Report",
            "structure": [{"name": "finding", "type": "text", "required": True}],
        },
        headers=headers,
    )
    assert tpl.status_code == 201
    template_id = tpl.json()["id"]

    rpt = client.post(
        "/api/reports",
        json={"template_id": template_id, "title": "Test Report", "content": {}},
        headers=headers,
    )
    assert rpt.status_code == 201
    return token, str(rpt.json()["id"])


def test_populate_returns_503_without_gcp(client: TestClient) -> None:
    """POST /api/reports/{id}/populate returns 503 when GCP_PROJECT_ID not set."""
    token, report_id = _auth_and_report(client)
    response = client.post(
        f"/api/reports/{report_id}/populate",
        json={"text": "CT chest shows bilateral pulmonary opacities."},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503
    assert "Vertex AI" in response.json().get("detail", "")


def test_generate_impression_returns_503_without_gcp(client: TestClient) -> None:
    """POST /api/reports/{id}/generate-impression returns 503 when GCP not configured."""
    token, report_id = _auth_and_report(client)
    client.put(
        f"/api/reports/{report_id}",
        json={"content": {"finding": "No acute findings."}},
        headers={"Authorization": f"Bearer {token}"},
    )
    response = client.post(
        f"/api/reports/{report_id}/generate-impression",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503


def test_generate_impression_400_when_no_content(client: TestClient) -> None:
    """POST /api/reports/{id}/generate-impression returns 400 when no findings."""
    token, report_id = _auth_and_report(client)
    response = client.post(
        f"/api/reports/{report_id}/generate-impression",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 400
    assert "No findings" in response.json().get("detail", "")
