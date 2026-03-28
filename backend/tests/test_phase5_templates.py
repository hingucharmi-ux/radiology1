"""Phase 5: Templates CRUD API tests."""

import uuid

import pytest
from fastapi.testclient import TestClient


def _auth_headers(client: TestClient) -> dict[str, str]:
    """Register a user and return Authorization headers."""
    client.post(
        "/api/auth/register",
        json={
            "email": f"template_test_{uuid.uuid4().hex[:8]}@example.com",
            "password": "password123",
            "name": "Template Tester",
            "role": "doctor",
        },
    )
    login = client.post(
        "/api/auth/login",
        json={
            "email": client.cookies.get("none") or "will fail",
        },
    )
    # Get from last request - we need the email we used
    # Use a fixed email for this test session
    email = f"tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "password123",
            "name": "Template Tester",
            "role": "doctor",
        },
    )
    token = reg.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_template(client: TestClient) -> None:
    """POST /api/templates creates a template."""
    email = f"create_tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "User", "role": "doctor"},
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/api/templates",
        json={
            "name": "CT Abdomen Report",
            "structure": [
                {"name": "finding", "type": "text", "required": True},
                {"name": "impression", "type": "text", "required": False},
            ],
            "is_active": True,
        },
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "CT Abdomen Report"
    assert len(data["structure"]) == 2
    assert data["structure"][0]["name"] == "finding"
    assert data["is_active"] is True
    assert "id" in data
    assert "created_by" in data


def test_list_templates(client: TestClient) -> None:
    """GET /api/templates returns user's templates."""
    email = f"list_tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "User", "role": "doctor"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Create a template
    client.post(
        "/api/templates",
        json={
            "name": "MRI Brain",
            "structure": [{"name": "finding", "type": "text", "required": True}],
        },
        headers=headers,
    )

    response = client.get("/api/templates", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    names = [t["name"] for t in data]
    assert "MRI Brain" in names


def test_get_template(client: TestClient) -> None:
    """GET /api/templates/{id} returns single template."""
    email = f"get_tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "User", "role": "doctor"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    create = client.post(
        "/api/templates",
        json={
            "name": "Ultrasound Report",
            "structure": [{"name": "finding", "type": "text"}],
        },
        headers=headers,
    )
    template_id = create.json()["id"]

    response = client.get(f"/api/templates/{template_id}", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == template_id
    assert data["name"] == "Ultrasound Report"


def test_get_template_not_found(client: TestClient) -> None:
    """GET /api/templates/{id} with wrong id returns 404."""
    email = f"nf_tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "User", "role": "doctor"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    fake_id = str(uuid.uuid4())
    response = client.get(f"/api/templates/{fake_id}", headers=headers)
    assert response.status_code == 404


def test_update_template(client: TestClient) -> None:
    """PUT /api/templates/{id} updates template."""
    email = f"upd_tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "User", "role": "doctor"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    create = client.post(
        "/api/templates",
        json={"name": "Original", "structure": [{"name": "x", "type": "text"}]},
        headers=headers,
    )
    template_id = create.json()["id"]

    response = client.put(
        f"/api/templates/{template_id}",
        json={"name": "Updated Name", "is_active": False},
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["is_active"] is False


def test_delete_template(client: TestClient) -> None:
    """DELETE /api/templates/{id} removes template."""
    email = f"del_tpl_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "User", "role": "doctor"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    create = client.post(
        "/api/templates",
        json={"name": "To Delete", "structure": []},
        headers=headers,
    )
    template_id = create.json()["id"]

    response = client.delete(f"/api/templates/{template_id}", headers=headers)
    assert response.status_code == 204

    get_response = client.get(f"/api/templates/{template_id}", headers=headers)
    assert get_response.status_code == 404


def test_templates_require_auth(client: TestClient) -> None:
    """All template endpoints require valid JWT."""
    # Create without auth
    r = client.post(
        "/api/templates",
        json={"name": "X", "structure": []},
    )
    assert r.status_code == 401

    # List without auth
    assert client.get("/api/templates").status_code == 401
