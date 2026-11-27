"""Every endpoint exists, requires login, and answers 501 until its use case is built.

When you implement a use case, remove its line from STUBBED_ENDPOINTS and write real tests
for it in your app's tests folder.
"""

import pytest

pytestmark = pytest.mark.django_db

STUBBED_ENDPOINTS = [
    ("get", "/api/survey/"),
    ("post", "/api/survey/"),
    ("get", "/api/foods/"),
    ("post", "/api/foods/"),
    ("get", "/api/foods/1/"),
    ("get", "/api/meal-presets/"),
    ("post", "/api/meal-presets/"),
    ("get", "/api/meal-presets/1/"),
    ("put", "/api/meal-presets/1/"),
    ("delete", "/api/meal-presets/1/"),
    ("get", "/api/meal-plans/week/"),
    ("put", "/api/meal-plans/1/"),
    ("post", "/api/meal-plans/1/apply-preset/"),
    ("post", "/api/meals/1/insert-preset/"),
    ("get", "/api/weekly-presets/"),
    ("post", "/api/weekly-presets/"),
    ("post", "/api/meal-items/1/check/"),
    ("get", "/api/goals/"),
    ("put", "/api/goals/"),
    ("get", "/api/weights/"),
    ("post", "/api/weights/"),
    ("get", "/api/calendar/"),
]


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_endpoint_requires_login(api_client, method, url):
    assert getattr(api_client, method)(url).status_code == 403


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_endpoint_is_stubbed(auth_client, method, url):
    response = getattr(auth_client, method)(url, {}, format="json")
    assert response.status_code == 501
    assert response.data["detail"].startswith("Not implemented yet")


def test_health_is_public_and_checks_database(api_client):
    response = api_client.get("/api/health/")
    assert response.status_code == 200
    assert response.data == {"status": "ok", "database": "ok"}


def test_responses_carry_server_timing_header(api_client):
    response = api_client.get("/api/health/")
    assert response["Server-Timing"].startswith("app;dur=")
