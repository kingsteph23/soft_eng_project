"""Endpoints and behaviour shared by the whole API.

The not-yet-built endpoints are checked per app, in apps/<app>/tests/test_endpoints.py.
"""

import pytest

pytestmark = pytest.mark.django_db


def test_health_is_public_and_checks_database(api_client):
    response = api_client.get("/api/health/")
    assert response.status_code == 200
    assert response.data == {"status": "ok", "database": "ok"}


def test_responses_carry_server_timing_header(api_client):
    response = api_client.get("/api/health/")
    assert response["Server-Timing"].startswith("app;dur=")
