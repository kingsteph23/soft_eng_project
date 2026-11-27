"""Deleting an account removes all of that user's data and nothing shared."""

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.foods.models import Food, Recipe, RecipeIngredient
from apps.mealplans.models import Meal, MealItem, MealPlan
from apps.onboarding.models import SurveyResponse
from apps.progress.models import Goal, GoalProgress, GoalType, WeightEntry
from conftest import TEST_PASSWORD

pytestmark = pytest.mark.django_db


@pytest.fixture
def user_with_data(user):
    usda = Food.objects.create(source=Food.Source.USDA, name="Oats")
    mine = Food.objects.create(source=Food.Source.CUSTOM, owner=user, name="My granola")
    plan = MealPlan.objects.create(user=user, week_start="2026-11-30")
    meal = Meal.objects.create(plan=plan, day_of_week=0, name="Breakfast")
    MealItem.objects.create(meal=meal, food=mine, quantity_g=50, checked_at=timezone.now())
    MealItem.objects.create(meal=meal, food=usda, quantity_g=40)
    recipe = Recipe.objects.create(owner=user, name="Granola bowl")
    RecipeIngredient.objects.create(recipe=recipe, food=mine, quantity_g=60)
    survey = SurveyResponse.objects.create(
        user=user,
        height_cm=170,
        weight_kg=70,
        activity_level="light",
        planning_mode="manual",
    )
    survey.favorite_foods.add(mine)
    goal = Goal.objects.create(
        user=user, goal_type=GoalType.WEIGHT_CHANGE, horizon="long_term", direction="lose"
    )
    GoalProgress.objects.create(goal=goal, date="2026-11-30", value=1)
    WeightEntry.objects.create(user=user, weight_kg=70)
    return usda


def test_delete_account_removes_everything_the_user_owns(user, user_with_data, api_client):
    usda_food = user_with_data
    api_client.force_authenticate(user=user)

    wrong = api_client.post("/api/auth/delete-account/", {"password": "nope"}, format="json")
    assert wrong.status_code == 400 and User.objects.filter(pk=user.pk).exists()

    ok = api_client.post("/api/auth/delete-account/", {"password": TEST_PASSWORD}, format="json")
    assert ok.status_code == 204

    assert not User.objects.filter(pk=user.pk).exists()
    for model in (MealPlan, MealItem, Recipe, SurveyResponse, Goal, GoalProgress, WeightEntry):
        assert not model.objects.exists(), model.__name__
    assert not Food.objects.filter(source=Food.Source.CUSTOM).exists()
    assert Food.objects.filter(pk=usda_food.pk).exists()  # shared data is untouched


def test_a_used_food_cannot_be_deleted_on_its_own(user, user_with_data):
    from django.db.models import RestrictedError

    with pytest.raises(RestrictedError):
        Food.objects.get(name="My granola").delete()  # archive it instead


def test_delete_account_requires_login(api_client):
    assert api_client.post("/api/auth/delete-account/", {"password": "x"}).status_code == 403
