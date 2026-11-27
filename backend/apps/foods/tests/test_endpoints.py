"""Food endpoints: each requires login and answers 501 until built.
When you build one, delete its line below and write real tests for it."""

import pytest

from common.testing import assert_requires_login, assert_stubbed

pytestmark = pytest.mark.django_db

STUBBED_ENDPOINTS = [
    ("get", "/api/foods/"),
    ("post", "/api/foods/"),
    ("get", "/api/foods/1/"),
    ("put", "/api/foods/1/"),
    ("delete", "/api/foods/1/"),
    ("get", "/api/recipes/"),
    ("post", "/api/recipes/"),
    ("get", "/api/recipes/1/"),
    ("put", "/api/recipes/1/"),
    ("delete", "/api/recipes/1/"),
]


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_requires_login(api_client, method, url):
    assert_requires_login(api_client, method, url)


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_is_stubbed(auth_client, method, url):
    assert_stubbed(auth_client, method, url)
