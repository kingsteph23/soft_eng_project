"""UC6, UC7 and UC9 through the API."""

from datetime import timedelta

import pytest

from apps.accounts.models import User
from apps.foods.models import Food, Recipe, RecipeIngredient
from apps.mealplans.models import Meal, MealItem, MealPlan
from common.weeks import local_today, week_start_of

pytestmark = pytest.mark.django_db


@pytest.fixture
def chicken(db):
    return Food.objects.create(
        source=Food.Source.USDA, name="Chicken", calories_kcal=165, protein_g=31, carbs_g=0, fat_g=4
    )


@pytest.fixture
def week(user, chicken):
    """This week's plan with one meal today and one tomorrow-or-later item."""
    today = local_today(user.timezone)
    plan = MealPlan.objects.create(user=user, week_start=week_start_of(today))
    meal = Meal.objects.create(plan=plan, day_of_week=today.weekday(), name="Lunch")
    MealItem.objects.create(meal=meal, food=chicken, quantity_g=200)
    return plan


def test_view_week_has_daily_totals(auth_client, week):
    response = auth_client.get("/api/meal-plans/week/")
    assert response.status_code == 200
    day = local_today("America/New_York").weekday()
    totals = response.json()["daily_totals"][day]
    assert totals["planned"]["calories_kcal"] == "330.0"  # 165 kcal/100 g x 200 g
    assert totals["eaten"]["calories_kcal"] == "0.0"


def test_view_other_week_creates_it_empty(auth_client, user):
    monday = week_start_of(local_today(user.timezone)) + timedelta(days=14)
    response = auth_client.get(f"/api/meal-plans/week/?week_start={monday}")
    assert response.status_code == 200 and response.data["meals"] == []


def test_check_off_counts_as_eaten_and_marks_the_calendar(auth_client, week):
    item = MealItem.objects.get(meal__plan=week)
    response = auth_client.post(
        f"/api/meal-items/{item.pk}/check/", {"checked": True}, format="json"
    )
    assert response.status_code == 200 and response.data["checked"] is True
    day = local_today("America/New_York").weekday()
    totals = auth_client.get("/api/meal-plans/week/").json()["daily_totals"][day]
    assert totals["eaten"]["calories_kcal"] == "330.0"
    days = auth_client.get("/api/calendar/").data["days"]
    assert days[-1]["complete"] is True


def test_cannot_log_food_for_a_future_day(auth_client, user, chicken):
    next_week = week_start_of(local_today(user.timezone)) + timedelta(days=7)
    plan = MealPlan.objects.create(user=user, week_start=next_week)
    item = MealItem.objects.create(
        meal=Meal.objects.create(plan=plan, day_of_week=0, name="Lunch"),
        food=chicken,
        quantity_g=100,
    )
    response = auth_client.post(
        f"/api/meal-items/{item.pk}/check/", {"checked": True}, format="json"
    )
    assert response.status_code == 400


def test_edit_keeps_checked_items(auth_client, week, chicken):
    item = MealItem.objects.get(meal__plan=week)
    auth_client.post(f"/api/meal-items/{item.pk}/check/", {"checked": True}, format="json")
    plan = auth_client.get("/api/meal-plans/week/").data
    meal = plan["meals"][0]
    meal["items"].append({"food_id": chicken.pk, "quantity_g": "50", "position": 1})
    for line in meal["items"]:
        line["food_id"] = line.get("food_id") or line["food"]["id"]
    response = auth_client.put(f"/api/meal-plans/{plan['id']}/", plan, format="json")
    assert response.status_code == 200, response.data
    items = response.data["meals"][0]["items"]
    assert len(items) == 2 and [i["checked"] for i in items] == [True, False]


def test_cannot_use_another_users_custom_food(auth_client, week):
    other = User.objects.create_user(email="other@example.com", password="x")
    secret = Food.objects.create(
        source=Food.Source.CUSTOM, owner=other, name="Secret", calories_kcal=1
    )
    plan = auth_client.get("/api/meal-plans/week/").data
    plan["meals"][0]["items"] = [{"food_id": secret.pk, "quantity_g": "10", "position": 0}]
    response = auth_client.put(f"/api/meal-plans/{plan['id']}/", plan, format="json")
    assert response.status_code == 400


def test_cannot_touch_another_users_plan(api_client, week):
    other = User.objects.create_user(email="other@example.com", password="x")
    api_client.force_authenticate(other)
    item = MealItem.objects.get(meal__plan=week)
    assert (
        api_client.post(
            f"/api/meal-items/{item.pk}/check/", {"checked": True}, format="json"
        ).status_code
        == 404
    )
    assert (
        api_client.put(f"/api/meal-plans/{week.pk}/", {"meals": []}, format="json").status_code
        == 404
    )


def test_insert_recipe_copies_scaled_ingredients(auth_client, user, week, chicken):
    recipe = Recipe.objects.create(owner=user, name="Bowl", servings=2)
    RecipeIngredient.objects.create(recipe=recipe, food=chicken, quantity_g=300)
    meal = Meal.objects.get(plan=week)
    response = auth_client.post(
        f"/api/meals/{meal.pk}/insert-recipe/",
        {"recipe_id": recipe.pk, "servings": 1},
        format="json",
    )
    assert response.status_code == 200
    copied = MealItem.objects.get(meal=meal, from_recipe=recipe)
    assert copied.quantity_g == 150


def test_weekly_preset_round_trip(auth_client, user, week):
    response = auth_client.post(
        "/api/weekly-presets/", {"plan_id": week.pk, "name": "Cut"}, format="json"
    )
    assert response.status_code == 201
    preset_id = response.data["id"]
    assert [p["name"] for p in auth_client.get("/api/weekly-presets/").data] == ["Cut"]
    Meal.objects.filter(plan=week).delete()
    response = auth_client.post(
        f"/api/meal-plans/{week.pk}/apply-preset/", {"weekly_preset_id": preset_id}, format="json"
    )
    assert response.status_code == 200 and len(response.data["meals"]) == 1
