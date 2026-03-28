"""Phase 4: Authentication (JWT) API tests."""

import uuid

import pytest

from tests.conftest import SyncASGIClient


def test_register_success(async_client: SyncASGIClient) -> None:
    """POST /api/auth/register creates user and returns tokens."""
    email = f"test_phase4_{uuid.uuid4().hex[:8]}@example.com"
    response = async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "securepassword123",
            "name": "Test User",
            "role": "doctor",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "user" in data
    assert data["user"]["email"] == email
    assert data["user"]["name"] == "Test User"
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert "password" not in str(data)


def test_register_duplicate_email(async_client: SyncASGIClient) -> None:
    """POST /api/auth/register with existing email returns 400."""
    email = f"dup_{uuid.uuid4().hex[:8]}@example.com"
    async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "password123",
            "name": "First User",
            "role": "doctor",
        },
    )
    response = async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "otherpassword",
            "name": "Second User",
            "role": "doctor",
        },
    )
    assert response.status_code == 400
    assert "already registered" in response.json().get("detail", "").lower()


def test_register_validation(async_client: SyncASGIClient) -> None:
    """POST /api/auth/register rejects invalid input."""
    # Short password
    r = async_client.post(
        "/api/auth/register",
        json={"email": "a@b.com", "password": "short", "name": "Test"},
    )
    assert r.status_code == 422

    # Invalid email
    r2 = async_client.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "longenough123", "name": "Test"},
    )
    assert r2.status_code == 422


def test_login_success(async_client: SyncASGIClient) -> None:
    """POST /api/auth/login returns tokens for valid credentials."""
    email = f"login_test_{uuid.uuid4().hex[:8]}@example.com"
    async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "mypassword123",
            "name": "Login User",
            "role": "doctor",
        },
    )
    response = async_client.post(
        "/api/auth/login",
        json={"email": email, "password": "mypassword123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["email"] == email
    assert "access_token" in data
    assert "refresh_token" in data


def test_login_invalid_password(async_client: SyncASGIClient) -> None:
    """POST /api/auth/login with wrong password returns 401."""
    email = f"wrong_pwd_{uuid.uuid4().hex[:8]}@example.com"
    async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "correct12",
            "name": "User",
            "role": "doctor",
        },
    )
    response = async_client.post(
        "/api/auth/login",
        json={"email": email, "password": "wrong"},
    )
    assert response.status_code == 401
    assert "invalid" in response.json().get("detail", "").lower()


def test_login_nonexistent_user(async_client: SyncASGIClient) -> None:
    """POST /api/auth/login with unknown email returns 401."""
    response = async_client.post(
        "/api/auth/login",
        json={"email": "nonexistent@example.com", "password": "anything"},
    )
    assert response.status_code == 401


def test_refresh_token(async_client: SyncASGIClient) -> None:
    """POST /api/auth/refresh returns new access token."""
    email = f"refresh_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "pass12345",
            "name": "Refresh User",
            "role": "doctor",
        },
    )
    assert reg.status_code == 200, reg.text
    refresh_token = reg.json()["refresh_token"]

    response = async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data


def test_refresh_invalid_token(async_client: SyncASGIClient) -> None:
    """POST /api/auth/refresh with invalid token returns 401."""
    response = async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": "invalid.jwt.token"},
    )
    assert response.status_code == 401


def test_protected_route_without_token(async_client: SyncASGIClient) -> None:
    """GET /api/templates without Authorization returns 401."""
    response = async_client.get("/api/templates")
    assert response.status_code == 401


def test_protected_route_with_invalid_token(async_client: SyncASGIClient) -> None:
    """GET /api/templates with invalid Bearer token returns 401."""
    response = async_client.get(
        "/api/templates",
        headers={"Authorization": "Bearer invalid.token.here"},
    )
    assert response.status_code == 401


def test_protected_route_with_valid_token(async_client: SyncASGIClient) -> None:
    """GET /api/templates with valid token returns 200."""
    email = f"protected_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "pass12345",
            "name": "Protected User",
            "role": "doctor",
        },
    )
    assert reg.status_code == 200, reg.text
    token = reg.json()["access_token"]

    response = async_client.get(
        "/api/templates",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)
