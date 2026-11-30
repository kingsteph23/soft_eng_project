"""UC3 and UC4 through the API: goals, the calorie estimate and the first week."""

from decimal import Decimal

import pytest

from apps.mealplans.models import MealItem, MealPlan
from apps.progress.models import Goal, GoalType, MaintenanceEstimate, WeightEntry

pytestmark = pytest.mark.django_db


@pytest.fixture
def foods(fndds_foods):
    return fndds_foods


def survey(**changes):
    answers = {
        "weight_change_importance": 4,
        "muscle_change_importance": 3,
        "daily_vitamins_importance": 0,
        "new_foods_importance": 2,
        "taste_importance": 2,
        "sex": "male",
        "height_cm": "180",
        "weight_kg": "85",
        "activity_level": "moderate",
        "pregnant_or_breastfeeding": False,
        "allergies": [],
        "dietary_restrictions": [],
        "avoided_ingredients": [],
        "favorite_foods": [],
        "available_foods": [],
        "meal_structure": [],
        "planning_mode": "automatic",
        "weight_direction": "lose",
        "weekly_rate_kg": "0.5",
    }
    return answers | changes


def test_survey_creates_goals_estimate_weight_and_a_generated_week(auth_client, user, foods):
    response = auth_client.post("/api/survey/", survey(), format="json")
    assert response.status_code == 201, response.data
    user.refresh_from_db()
    assert user.planning_mode == "automatic"
    assert WeightEntry.objects.get(user=user).weight_kg == Decimal("85")

    # Mifflin-St Jeor: 10*85 + 6.25*180 - 5*age + 5, times 1.55 (moderate)
    estimate = MaintenanceEstimate.objects.get(user=user)
    assert 2700 < estimate.calories_kcal < 3000
    calories = Goal.objects.get(user=user, goal_type=GoalType.DAILY_CALORIES, is_active=True)
    assert calories.target_value == estimate.calories_kcal - 550  # 0.5 kg/week x 7700 / 7

    assert not Goal.objects.filter(user=user, goal_type=GoalType.DAILY_VITAMINS).exists()
    assert MealItem.objects.filter(meal__plan__user=user).count() > 20
    assert auth_client.get("/api/auth/me/").data["has_completed_survey"] is True


def test_manual_mode_starts_with_a_blank_week(auth_client, user, foods):
    assert (
        auth_client.post("/api/survey/", survey(planning_mode="manual"), format="json").status_code
        == 201
    )
    plan = MealPlan.objects.get(user=user)
    assert not plan.meals.exists()


def test_allergies_are_never_planned(auth_client, user, foods):
    from apps.foods.models import Allergen

    peanuts = Allergen.objects.get(code="peanuts").pk
    auth_client.post("/api/survey/", survey(allergies=[peanuts]), format="json")
    names = MealItem.objects.filter(meal__plan__user=user).values_list("food__name", flat=True)
    assert names and not any("Peanut" in name for name in names)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"weekly_rate_kg": "1.0"}, "weekly_rate_kg"),  # above 0.9 kg/week
        ({"weight_kg": "55", "height_cm": "180"}, "weight_direction"),  # BMI 17
        ({"pregnant_or_breastfeeding": True}, "weight_direction"),
    ],
)
def test_weight_loss_health_rules(auth_client, foods, changes, field):
    response = auth_client.post("/api/survey/", survey(**changes), format="json")
    assert response.status_code == 400
    assert field in response.data


def test_calorie_target_never_below_the_floor(auth_client, user, foods):
    # A small, sedentary woman losing 0.9 kg/week would get about 850 kcal: clamped to 1000.
    answers = survey(
        sex="female",
        height_cm="150",
        weight_kg="50",
        activity_level="sedentary",
        weekly_rate_kg="0.9",
    )
    assert auth_client.post("/api/survey/", answers, format="json").status_code == 201
    calories = Goal.objects.get(user=user, goal_type=GoalType.DAILY_CALORIES, is_active=True)
    assert calories.target_value == 1000


def test_get_returns_latest_answers(auth_client, foods):
    assert auth_client.get("/api/survey/").status_code == 404
    auth_client.post("/api/survey/", survey(), format="json")
    response = auth_client.get("/api/survey/")
    assert response.status_code == 200
    assert response.data["weight_direction"] == "lose"
