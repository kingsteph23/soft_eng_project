"""Food database search and UC8 custom foods and recipes through the API."""

import pytest

from apps.accounts.models import User
from apps.foods.models import Food, Recipe
from apps.mealplans.models import Meal, MealItem, MealPlan

pytestmark = pytest.mark.django_db


@pytest.fixture
def chicken(db):
    return Food.objects.create(
        source=Food.Source.USDA,
        name="Chicken, broilers or fryers, breast, meat only, cooked, roasted",
        calories_kcal=165,
        protein_g=31,
    )


def test_search_matches_every_word(auth_client, chicken):
    Food.objects.create(source=Food.Source.USDA, name="Chicken, raw", calories_kcal=120)
    response = auth_client.get("/api/foods/?search=chicken roasted")
    assert response.status_code == 200
    assert [f["name"] for f in response.data["results"]] == [chicken.name]


def test_custom_food_is_private(auth_client, api_client):
    response = auth_client.post(
        "/api/foods/",
        {
            "name": "My shake",
            "calories_kcal": "50",
            "portions": [{"description": "1 bottle", "gram_weight": "330", "position": 0}],
        },
        format="json",
    )
    assert response.status_code == 201
    food_id = response.data["id"]
    assert (
        auth_client.get(f"/api/foods/{food_id}/").data["portions"][0]["description"] == "1 bottle"
    )

    other = User.objects.create_user(email="other@example.com", password="x")
    api_client.force_authenticate(other)
    assert api_client.get(f"/api/foods/{food_id}/").status_code == 404
    assert api_client.get("/api/foods/?search=shake").data["count"] == 0


def test_editing_a_used_custom_food_creates_a_new_version(auth_client, user):
    food = Food.objects.create(
        source=Food.Source.CUSTOM, owner=user, name="Shake", calories_kcal=50
    )
    plan = MealPlan.objects.create(user=user, week_start="2026-11-23")
    MealItem.objects.create(
        meal=Meal.objects.create(plan=plan, day_of_week=0, name="M"), food=food, quantity_g=100
    )
    response = auth_client.put(
        f"/api/foods/{food.pk}/", {"name": "Shake", "calories_kcal": "60"}, format="json"
    )
    assert response.status_code == 200
    new = Food.objects.get(pk=response.data["id"])
    food.refresh_from_db()
    assert new.pk != food.pk and new.previous_version == food and food.is_archived
    assert MealItem.objects.get().food == food  # the past day keeps its original numbers


def test_archive_hides_custom_food(auth_client, user):
    food = Food.objects.create(
        source=Food.Source.CUSTOM, owner=user, name="Shake", calories_kcal=50
    )
    assert auth_client.delete(f"/api/foods/{food.pk}/").status_code == 204
    assert auth_client.get("/api/foods/?search=shake").data["count"] == 0


def test_recipe_nutrition_is_computed(auth_client, chicken):
    response = auth_client.post(
        "/api/recipes/",
        {
            "name": "Bowl",
            "instructions": "",
            "servings": 2,
            "prep_time_minutes": None,
            "ingredients": [{"food_id": chicken.pk, "quantity_g": "200", "position": 0}],
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    assert response.data["nutrition"]["per_serving"]["calories_kcal"] == 165.0


def test_users_cannot_edit_shared_recipes(auth_client, chicken):
    shared = Recipe.objects.create(name="Shared", is_shared=True)
    body = {
        "name": "Mine now",
        "instructions": "",
        "servings": 1,
        "prep_time_minutes": None,
        "ingredients": [{"food_id": chicken.pk, "quantity_g": "100", "position": 0}],
    }
    assert auth_client.put(f"/api/recipes/{shared.pk}/", body, format="json").status_code == 400
    assert auth_client.delete(f"/api/recipes/{shared.pk}/").status_code == 400
    assert [r["name"] for r in auth_client.get("/api/recipes/").data] == ["Shared"]
