"""Meal plan endpoints: each requires login and answers 501 until built.
When you build one, delete its line below and write real tests for it."""

import pytest

from common.testing import assert_requires_login, assert_stubbed

pytestmark = pytest.mark.django_db

STUBBED_ENDPOINTS = [
    ("get", "/api/meal-plans/week/"),
    ("put", "/api/meal-plans/1/"),
    ("post", "/api/meal-plans/1/apply-preset/"),
    ("post", "/api/meals/1/insert-preset/"),
    ("get", "/api/weekly-presets/"),
    ("post", "/api/weekly-presets/"),
    ("post", "/api/meal-items/1/check/"),
]


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_requires_login(api_client, method, url):
    assert_requires_login(api_client, method, url)


@pytest.mark.parametrize(("method", "url"), STUBBED_ENDPOINTS)
def test_is_stubbed(auth_client, method, url):
    assert_stubbed(auth_client, method, url)
