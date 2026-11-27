"""Shared pytest fixtures. Run the tests with:  docker compose run --rm backend pytest"""

from datetime import date

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

TEST_PASSWORD = "a-Strong-test-passw0rd"


@pytest.fixture
def user(db) -> User:
    return User.objects.create_user(
        email="alex@example.com",
        password=TEST_PASSWORD,
        timezone="America/New_York",
        date_of_birth=date(1999, 5, 20),
    )


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def auth_client(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client
