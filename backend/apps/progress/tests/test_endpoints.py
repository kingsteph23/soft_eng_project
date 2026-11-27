"""Goals and progress endpoints: each requires login and answers 501 until built.
When you build one, delete its line below and write real tests for it."""

import pytest

from common.testing import assert_requires_login, assert_stubbed

pytestmark = pytest.mark.django_db

STUBBED_ENDPOINTS = [
    ("get", "/api/goals/"),
    ("put", "/api/goals/"),
    ("get", "/api/weights/"),
    ("post", "/api/weights/"),
    ("get", "/api/calendar/"),
]


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_requires_login(api_client, method, url):
    assert_requires_login(api_client, method, url)


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_is_stubbed(auth_client, method, url):
    assert_stubbed(auth_client, method, url)
