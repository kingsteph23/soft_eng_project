"""Shared vs private data: who can see which foods and recipes; the survey reference lists."""

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.foods.models import Allergen, DietaryRestriction, Food, Recipe
from apps.foods.services import foods_visible_to, recipes_visible_to

pytestmark = pytest.mark.django_db


@pytest.fixture
def other_user(db):
    return User.objects.create_user(email="other@example.com", password="x")


def test_users_see_usda_foods_and_only_their_own_custom_foods(user, other_user):
    usda = Food.objects.create(source=Food.Source.USDA, name="Oats")
    mine = Food.objects.create(source=Food.Source.CUSTOM, owner=user, name="My granola")
    theirs = Food.objects.create(source=Food.Source.CUSTOM, owner=other_user, name="Their bar")

    visible = set(foods_visible_to(user))
    assert usda in visible and mine in visible
    assert theirs not in visible


def test_archived_foods_are_hidden_unless_asked_for(user):
    old = Food.objects.create(
        source=Food.Source.CUSTOM, owner=user, name="Old recipe", is_archived=True
    )
    assert old not in foods_visible_to(user)
    assert old in foods_visible_to(user, include_archived=True)


def test_recipes_shared_plus_own(user, other_user):
    shared = Recipe.objects.create(name="Overnight oats", is_shared=True)  # Recipe Database
    mine = Recipe.objects.create(owner=user, name="My smoothie")
    theirs = Recipe.objects.create(owner=other_user, name="Their stew")

    visible = set(recipes_visible_to(user))
    assert shared in visible and mine in visible
    assert theirs not in visible


def test_reference_lists_are_seeded_and_served(auth_client):
    assert Allergen.objects.count() == 9  # the 9 major US food allergens
    assert DietaryRestriction.objects.filter(code="vegan").exists()

    allergens = auth_client.get("/api/allergens/")
    assert allergens.status_code == 200
    assert {"code": "sesame", "name": "Sesame"}.items() <= next(
        a for a in allergens.data if a["code"] == "sesame"
    ).items()
    assert auth_client.get("/api/dietary-restrictions/").status_code == 200


def test_reference_lists_require_login(api_client):
    assert api_client.get("/api/allergens/").status_code == 403


def test_display_names_are_optional_and_may_repeat(user, auth_client):
    User.objects.create_user(email="b@example.com", password="x", display_name="Sam")
    response = auth_client.patch("/api/auth/me/", {"display_name": "  Sam  "}, format="json")
    assert response.status_code == 200 and response.data["display_name"] == "Sam"
    assert "email" in response.data  # the user's own email; never exposed to other users


def test_a_custom_food_without_owner_is_visible_to_nobody(user):
    orphan = Food(source=Food.Source.CUSTOM, owner=None, name="Orphan")
    with pytest.raises(ValidationError):
        orphan.full_clean()  # the app refuses it
    orphan.save()  # even if it slipped into the database...
    assert orphan not in foods_visible_to(user)  # ...nobody would see it
