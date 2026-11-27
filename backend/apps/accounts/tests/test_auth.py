"""UC1 Register and UC2 Log In."""

import pytest

from apps.accounts.models import User
from conftest import TEST_PASSWORD

pytestmark = pytest.mark.django_db


def test_register_creates_account_signs_in_and_stores_timezone(api_client):
    response = api_client.post(
        "/api/auth/register/",
        {"email": "New@Example.com", "password": TEST_PASSWORD, "timezone": "America/Los_Angeles"},
        format="json",
    )
    assert response.status_code == 201
    assert response.data["email"] == "new@example.com"
    assert response.data["timezone"] == "America/Los_Angeles"
    assert response.data["has_completed_survey"] is False

    user = User.objects.get(email="new@example.com")
    assert user.password != TEST_PASSWORD  # stored hashed
    assert api_client.get("/api/auth/me/").status_code == 200  # signed in for the session


def test_register_rejects_duplicate_email(api_client, user):
    response = api_client.post(
        "/api/auth/register/",
        {"email": "ALEX@example.com", "password": TEST_PASSWORD},
        format="json",
    )
    assert response.status_code == 400
    assert "email" in response.data


def test_register_rejects_weak_password_and_bad_timezone(api_client):
    weak = api_client.post(
        "/api/auth/register/", {"email": "a@example.com", "password": "123"}, format="json"
    )
    assert weak.status_code == 400
    bad_tz = api_client.post(
        "/api/auth/register/",
        {"email": "b@example.com", "password": TEST_PASSWORD, "timezone": "Mars/Base"},
        format="json",
    )
    assert bad_tz.status_code == 400
    assert "timezone" in bad_tz.data


def test_login_and_logout(api_client, user):
    wrong = api_client.post(
        "/api/auth/login/", {"email": user.email, "password": "wrong"}, format="json"
    )
    assert wrong.status_code == 400

    ok = api_client.post(
        "/api/auth/login/", {"email": "ALEX@example.com", "password": TEST_PASSWORD}, format="json"
    )
    assert ok.status_code == 200
    assert ok.data["email"] == user.email

    assert api_client.post("/api/auth/logout/").status_code == 204
    assert api_client.get("/api/auth/me/").status_code == 403


def test_me_requires_login_and_updates_settings(api_client, auth_client):
    assert api_client.get("/api/auth/me/").status_code == 403
    response = auth_client.patch("/api/auth/me/", {"timezone": "Europe/London"}, format="json")
    assert response.status_code == 200
    assert response.data["timezone"] == "Europe/London"


def test_csrf_endpoint_sets_cookie(api_client):
    response = api_client.get("/api/auth/csrf/")
    assert response.status_code == 204
    assert "csrftoken" in response.cookies


def test_create_superuser_is_admin(db):
    admin = User.objects.create_superuser(email="admin@example.com", password=TEST_PASSWORD)
    assert admin.is_staff and admin.is_superuser
