"""Test helpers shared by every app.

Each app lists its not-yet-built endpoints in its own tests/test_endpoints.py (STUBBED_ENDPOINTS),
so teammates never edit the same list. When you build an endpoint, delete its line there and
write real tests for it.
"""

from rest_framework.test import APIClient


def assert_requires_login(api_client: APIClient, method: str, url: str) -> None:
    response = getattr(api_client, method)(url)
    assert response.status_code == 403, f"{method.upper()} {url} should require login"


def assert_stubbed(auth_client: APIClient, method: str, url: str) -> None:
    response = getattr(auth_client, method)(url, {}, format="json")
    assert response.status_code == 501, (
        f"{method.upper()} {url} returned {response.status_code}. If you implemented it, "
        "remove it from STUBBED_ENDPOINTS in this app's tests/test_endpoints.py."
    )
    assert response.data["detail"].startswith("Not implemented yet")
