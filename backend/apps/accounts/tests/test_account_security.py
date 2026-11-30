"""Change password, change email, and password reset by email."""

import re

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import User
from conftest import TEST_PASSWORD

pytestmark = pytest.mark.django_db
NEW_PASSWORD = "another-Strong-passw0rd"


@pytest.fixture
def client_logged_in(user):
    """A real session (not force_authenticate), to check the session survives changes."""
    client = APIClient()
    assert (
        client.post(
            "/api/auth/login/", {"email": user.email, "password": TEST_PASSWORD}, format="json"
        ).status_code
        == 200
    )
    return client


def test_change_password_keeps_you_signed_in(client_logged_in, user):
    response = client_logged_in.post(
        "/api/auth/change-password/",
        {"current_password": TEST_PASSWORD, "new_password": NEW_PASSWORD},
        format="json",
    )
    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert client_logged_in.get("/api/auth/me/").status_code == 200  # still signed in


@pytest.mark.parametrize(
    ("current", "new", "field"),
    [
        ("wrong-password", NEW_PASSWORD, "current_password"),
        (TEST_PASSWORD, "12345678", "new_password"),  # too common / numeric
        (TEST_PASSWORD, "short", "new_password"),
    ],
)
def test_change_password_errors(auth_client, current, new, field):
    response = auth_client.post(
        "/api/auth/change-password/",
        {"current_password": current, "new_password": new},
        format="json",
    )
    assert response.status_code == 400 and field in response.data


def test_change_email(auth_client, user):
    response = auth_client.post(
        "/api/auth/change-email/",
        {"current_password": TEST_PASSWORD, "new_email": "New.Address@Example.com"},
        format="json",
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.email == "new.address@example.com"


def test_change_email_errors(auth_client):
    User.objects.create_user(email="taken@example.com", password="x")
    wrong = auth_client.post(
        "/api/auth/change-email/",
        {"current_password": "nope", "new_email": "free@example.com"},
        format="json",
    )
    taken = auth_client.post(
        "/api/auth/change-email/",
        {"current_password": TEST_PASSWORD, "new_email": "TAKEN@example.com"},
        format="json",
    )
    assert wrong.status_code == 400 and "current_password" in wrong.data
    assert taken.status_code == 400 and "new_email" in taken.data


def reset_link_parts(message: str) -> tuple[str, str]:
    match = re.search(r"/reset-password\?uid=([\w-]+)&token=([\w-]+)", message)
    assert match, message
    return match.group(1), match.group(2)


def test_password_reset_by_email(api_client, user):
    response = api_client.post("/api/auth/password-reset/", {"email": user.email}, format="json")
    assert response.status_code == 204
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [user.email]
    uid, token = reset_link_parts(mail.outbox[0].body)

    response = api_client.post(
        "/api/auth/password-reset/confirm/",
        {"uid": uid, "token": token, "new_password": NEW_PASSWORD},
        format="json",
    )
    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)

    # The link works only once.
    again = api_client.post(
        "/api/auth/password-reset/confirm/",
        {"uid": uid, "token": token, "new_password": "yet-another-Passw0rd"},
        format="json",
    )
    assert again.status_code == 400


def test_password_reset_does_not_reveal_who_has_an_account(api_client):
    response = api_client.post(
        "/api/auth/password-reset/", {"email": "nobody@example.com"}, format="json"
    )
    assert response.status_code == 204 and len(mail.outbox) == 0


def test_password_reset_rejects_bad_links_and_weak_passwords(api_client, user):
    bad = api_client.post(
        "/api/auth/password-reset/confirm/",
        {"uid": "garbage", "token": "garbage", "new_password": NEW_PASSWORD},
        format="json",
    )
    assert bad.status_code == 400
    api_client.post("/api/auth/password-reset/", {"email": user.email}, format="json")
    uid, token = reset_link_parts(mail.outbox[0].body)
    weak = api_client.post(
        "/api/auth/password-reset/confirm/",
        {"uid": uid, "token": token, "new_password": "password"},
        format="json",
    )
    assert weak.status_code == 400 and "new_password" in weak.data


def test_changes_need_login(api_client):
    for url in ("/api/auth/change-password/", "/api/auth/change-email/"):
        assert api_client.post(url, {}, format="json").status_code == 403
