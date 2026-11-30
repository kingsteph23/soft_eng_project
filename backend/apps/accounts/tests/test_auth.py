"""UC1 Register and UC2 Log In."""

from datetime import date

import pytest

from apps.accounts.models import User
from common.weeks import local_today
from conftest import TEST_PASSWORD

pytestmark = pytest.mark.django_db

ADULT_DOB = "1999-05-20"


def years_ago(years: int, days_later: int = 0) -> str:
    # The app checks age on the user's LOCAL date (default timezone America/New_York), which
    # differs from the server's UTC date for a few hours each day.
    today = local_today("America/New_York")
    if (today.month, today.day) == (2, 29):  # keep the helper valid on leap days
        today = today.replace(day=28)
    born = today.replace(year=today.year - years)
    return date.fromordinal(born.toordinal() + days_later).isoformat()


def test_register_creates_account_signs_in_and_stores_timezone(api_client):
    response = api_client.post(
        "/api/auth/register/",
        {
            "email": "New@Example.com",
            "password": TEST_PASSWORD,
            "date_of_birth": ADULT_DOB,
            "timezone": "America/Los_Angeles",
        },
        format="json",
    )
    assert response.status_code == 201
    assert response.data["email"] == "new@example.com"
    assert response.data["timezone"] == "America/Los_Angeles"
    assert response.data["has_completed_survey"] is False
    assert response.data["date_of_birth"] == ADULT_DOB

    user = User.objects.get(email="new@example.com")
    assert user.password.startswith("argon2$argon2id$")  # hashed with Argon2id, never plain text
    assert TEST_PASSWORD not in user.password
    assert api_client.get("/api/auth/me/").status_code == 200  # signed in for the session


def test_register_rejects_duplicate_email(api_client, user):
    response = api_client.post(
        "/api/auth/register/",
        {"email": "ALEX@example.com", "password": TEST_PASSWORD, "date_of_birth": ADULT_DOB},
        format="json",
    )
    assert response.status_code == 400
    assert "email" in response.data


def test_register_rejects_weak_password_and_bad_timezone(api_client):
    weak = api_client.post(
        "/api/auth/register/",
        {"email": "a@example.com", "password": "123", "date_of_birth": ADULT_DOB},
        format="json",
    )
    assert weak.status_code == 400
    bad_tz = api_client.post(
        "/api/auth/register/",
        {
            "email": "b@example.com",
            "password": TEST_PASSWORD,
            "date_of_birth": ADULT_DOB,
            "timezone": "Mars/Base",
        },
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


@pytest.mark.parametrize(
    ("date_of_birth", "allowed"),
    [
        (years_ago(18, days_later=1), False),  # turns 18 tomorrow
        (years_ago(18), True),  # 18 today
        (years_ago(40), True),
        (years_ago(-1), False),  # in the future
    ],
)
def test_registration_is_18_plus(api_client, date_of_birth, allowed):
    response = api_client.post(
        "/api/auth/register/",
        {"email": "age@example.com", "password": TEST_PASSWORD, "date_of_birth": date_of_birth},
        format="json",
    )
    assert (response.status_code == 201) is allowed
    if not allowed:
        assert "date_of_birth" in response.data


def test_date_of_birth_is_required_and_cannot_be_changed_later(api_client, auth_client):
    missing = api_client.post(
        "/api/auth/register/", {"email": "x@example.com", "password": TEST_PASSWORD}, format="json"
    )
    assert missing.status_code == 400 and "date_of_birth" in missing.data
    changed = auth_client.patch("/api/auth/me/", {"date_of_birth": "2015-01-01"}, format="json")
    assert changed.data["date_of_birth"] != "2015-01-01"
