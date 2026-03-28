"""Phase 6: Reports CRUD API tests."""

import uuid

import pytest
from fastapi.testclient import TestClient


def _register_and_get_headers(client: TestClient) -> tuple[dict, str]:
    """Register user, return (headers, template_id)."""
    email = f"report_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "password123",
            "name": "Report Tester",
            "role": "doctor",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create a template (required for reports)
    tpl = client.post(
        "/api/templates",
        json={
            "name": "CT Report",
            "structure": [{"name": "finding", "type": "text", "required": True}],
        },
        headers=headers,
    )
    template_id = tpl.json()["id"]
    return headers, template_id


def test_create_report(client: TestClient) -> None:
    """POST /api/reports creates a report with template."""
    headers, template_id = _register_and_get_headers(client)

    response = client.post(
        "/api/reports",
        json={
            "template_id": template_id,
            "title": "Chest CT 2025-03-11",
            "content": {"finding": "No acute findings."},
        },
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Chest CT 2025-03-11"
    assert data["template_id"] == template_id
    assert data["content"]["finding"] == "No acute findings."
    assert data["status"] == "draft"
    assert "id" in data
    assert "user_id" in data


def test_create_report_invalid_template(client: TestClient) -> None:
    """POST /api/reports with non-existent template returns 404."""
    headers, _ = _register_and_get_headers(client)
    fake_template_id = str(uuid.uuid4())

    response = client.post(
        "/api/reports",
        json={
            "template_id": fake_template_id,
            "title": "Report",
            "content": {},
        },
        headers=headers,
    )
    assert response.status_code == 404


def test_list_reports_paginated(client: TestClient) -> None:
    """GET /api/reports returns paginated list of user's reports."""
    headers, template_id = _register_and_get_headers(client)

    # Create a couple of reports
    for i in range(3):
        client.post(
            "/api/reports",
            json={"template_id": template_id, "title": f"Report {i}", "content": {}},
            headers=headers,
        )

    response = client.get("/api/reports?page=1&page_size=2", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert len(data["items"]) <= 2
    assert data["total"] >= 3


def test_list_reports_status_filter(client: TestClient) -> None:
    """GET /api/reports?status=draft filters by status."""
    headers, template_id = _register_and_get_headers(client)

    client.post(
        "/api/reports",
        json={"template_id": template_id, "title": "Draft", "content": {}},
        headers=headers,
    )

    response = client.get("/api/reports?status=draft", headers=headers)
    assert response.status_code == 200
    items = response.json()["items"]
    if items:
        assert all(r["status"] == "draft" for r in items)


def test_get_report(client: TestClient) -> None:
    """GET /api/reports/{id} returns single report."""
    headers, template_id = _register_and_get_headers(client)

    create = client.post(
        "/api/reports",
        json={
            "template_id": template_id,
            "title": "My Report",
            "content": {"finding": "Normal study."},
        },
        headers=headers,
    )
    report_id = create.json()["id"]

    response = client.get(f"/api/reports/{report_id}", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == report_id
    assert data["title"] == "My Report"
    assert data["content"]["finding"] == "Normal study."


def test_get_report_not_found(client: TestClient) -> None:
    """GET /api/reports/{id} with wrong id returns 404."""
    headers, _ = _register_and_get_headers(client)
    fake_id = str(uuid.uuid4())
    response = client.get(f"/api/reports/{fake_id}", headers=headers)
    assert response.status_code == 404


def test_update_report(client: TestClient) -> None:
    """PUT /api/reports/{id} updates report fields."""
    headers, template_id = _register_and_get_headers(client)

    create = client.post(
        "/api/reports",
        json={
            "template_id": template_id,
            "title": "Original",
            "content": {},
        },
        headers=headers,
    )
    report_id = create.json()["id"]

    response = client.put(
        f"/api/reports/{report_id}",
        json={
            "title": "Updated Title",
            "content": {"finding": "Updated finding."},
            "status": "completed",
        },
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Updated Title"
    assert data["content"]["finding"] == "Updated finding."
    assert data["status"] == "completed"


def test_delete_report(client: TestClient) -> None:
    """DELETE /api/reports/{id} removes report."""
    headers, template_id = _register_and_get_headers(client)

    create = client.post(
        "/api/reports",
        json={"template_id": template_id, "title": "To Delete", "content": {}},
        headers=headers,
    )
    report_id = create.json()["id"]

    response = client.delete(f"/api/reports/{report_id}", headers=headers)
    assert response.status_code == 204

    get_response = client.get(f"/api/reports/{report_id}", headers=headers)
    assert get_response.status_code == 404


def test_reports_require_auth(client: TestClient) -> None:
    """All report endpoints require valid JWT."""
    assert client.post("/api/reports", json={}).status_code in (401, 422)
    assert client.get("/api/reports").status_code == 401
    assert client.get(f"/api/reports/{uuid.uuid4()}").status_code == 401


def test_reports_user_ownership(client: TestClient) -> None:
    """Users see only their own reports."""
    # User A creates report
    email_a = f"user_a_{uuid.uuid4().hex[:8]}@example.com"
    reg_a = client.post(
        "/api/auth/register",
        json={"email": email_a, "password": "pass123", "name": "User A", "role": "doctor"},
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    tpl_a = client.post(
        "/api/templates",
        json={"name": "T", "structure": [{"name": "x", "type": "text"}]},
        headers=headers_a,
    )
    create = client.post(
        "/api/reports",
        json={"template_id": tpl_a.json()["id"], "title": "A's Report", "content": {}},
        headers=headers_a,
    )
    report_id = create.json()["id"]

    # User B tries to access User A's report
    reg_b = client.post(
        "/api/auth/register",
        json={
            "email": f"user_b_{uuid.uuid4().hex[:8]}@example.com",
            "password": "pass123",
            "name": "User B",
            "role": "doctor",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    response = client.get(f"/api/reports/{report_id}", headers=headers_b)
    assert response.status_code == 404
