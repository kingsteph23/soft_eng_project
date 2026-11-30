"""The automatic plan generator: diets, the calorie target, macro ranges and current goals."""

from datetime import date

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.foods.models import DietaryRestriction, Food
from apps.mealplans.generator import generate
from apps.mealplans.models import MealItem
from apps.onboarding.services import submit_survey
from apps.progress import services as progress
from apps.progress.models import GoalType

pytestmark = pytest.mark.django_db


def usda(name, kcal, protein, category, carbs=10, fat=5):
    return Food.objects.create(
        source=Food.Source.USDA,
        name=name,
        category=category,
        calories_kcal=kcal,
        protein_g=protein,
        carbs_g=carbs,
        fat_g=fat,
    )


@pytest.fixture
def foods(db):
    return [
        usda(
            "Chicken, broilers or fryers, breast, meat only, cooked, roasted",
            165,
            31,
            "Poultry Products",
            0,
            4,
        ),
        usda(
            "Beans, black, mature seeds, cooked, boiled",
            132,
            9,
            "Legumes and Legume Products",
            24,
            1,
        ),
        usda(
            "Rice, white, long-grain, regular, enriched, cooked",
            130,
            3,
            "Cereal Grains and Pasta",
            28,
            0,
        ),
        usda("Broccoli, cooked, boiled, drained", 35, 2, "Vegetables and Vegetable Products", 7, 0),
        usda("Egg, whole, cooked, scrambled", 149, 10, "Dairy and Egg Products", 2, 11),
        usda("Yogurt, Greek, plain, nonfat", 59, 10, "Dairy and Egg Products", 4, 0),
        usda("Bread, whole-wheat, commercially prepared", 252, 12, "Baked Products", 43, 3),
        usda("Bananas, raw", 89, 1, "Fruits and Fruit Juices", 23, 0),
        usda("Nuts, almonds, dry roasted", 598, 21, "Nut and Seed Products", 21, 52),
        usda(
            "Tofu, firm, prepared with calcium sulfate",
            144,
            17,
            "Legumes and Legume Products",
            3,
            9,
        ),
    ]


def answers(**changes):
    return {
        "weight_change_importance": 3,
        "muscle_change_importance": 1,
        "daily_vitamins_importance": 0,
        "new_foods_importance": 2,
        "taste_importance": 2,
        "sex": "male",
        "height_cm": 180,
        "weight_kg": 85,
        "activity_level": "moderate",
        "pregnant_or_breastfeeding": False,
        "allergies": [],
        "dietary_restrictions": [],
        "avoided_ingredients": [],
        "favorite_foods": [],
        "available_foods": [],
        "meal_structure": [],
        "planning_mode": "automatic",
        "weight_direction": "maintain",
        "weekly_rate_kg": None,
    } | changes


def day_kcal(user, day=0):
    items = MealItem.objects.filter(meal__plan__user=user, meal__day_of_week=day)
    return sum(float(i.food.calories_kcal) * float(i.quantity_g) / 100 for i in items)


def test_days_land_close_to_the_calorie_target(user, foods):
    submit_survey(user, answers())
    target = progress.active_calorie_target(user)
    for day in range(7):
        assert abs(day_kcal(user, day) - target) <= target * 0.05


def test_vegan_breakfast_gets_a_plant_protein(user, foods):
    vegan = DietaryRestriction.objects.get(code="vegan")
    submit_survey(user, answers(dietary_restrictions=[vegan]))
    names = list(
        MealItem.objects.filter(meal__plan__user=user).values_list("food__name", flat=True)
    )
    assert any("Tofu" in n for n in names)
    assert not any(n.startswith(("Egg", "Yogurt", "Chicken")) for n in names)


def test_meal_macro_ranges_are_respected(user, foods):
    structure = [
        {
            "name": "Lunch",
            "meal_type": "lunch",
            "calories_min": 500,
            "calories_max": 900,
            "protein_g_min": 45,
        },
        {"name": "Dinner", "meal_type": "dinner", "calories_min": 500, "calories_max": 900},
    ]
    submit_survey(user, answers(meal_structure=structure))
    lunch = MealItem.objects.filter(meal__plan__user=user, meal__day_of_week=0, meal__name="Lunch")
    protein = sum(float(i.food.protein_g) * float(i.quantity_g) / 100 for i in lunch)
    assert protein >= 44  # rounding to 5 g portions


def test_plans_use_the_users_own_calorie_target(user, foods):
    submit_survey(user, answers())
    goal = user.goals.get(is_active=True, goal_type=GoalType.DAILY_CALORIES)
    goal.target_value, goal.is_custom_target = 2000, True
    goal.save()
    from apps.mealplans.services import generate_week
    from common.weeks import local_today, week_start_of

    generate_week(user, week_start_of(local_today(user.timezone)))
    assert abs(day_kcal(user) - 2000) <= 100


def test_generator_uses_current_goal_importance(user, foods):
    submit_survey(user, answers(new_foods_importance=5))
    week = date(2026, 11, 30)
    before = len(
        {p.food.pk for *_, picks in generate(user, week, None, 2500, False) for p in picks}
    )
    user.goals.filter(goal_type=GoalType.NEW_FOODS).update(is_active=False)  # removed in UC12
    after = len({p.food.pk for *_, picks in generate(user, week, None, 2500, False) for p in picks})
    assert after <= before


def test_generate_endpoint_creates_a_new_plan(auth_client, user, foods):
    submit_survey(user, answers(planning_mode="manual"))
    plan = auth_client.get("/api/meal-plans/week/").data
    assert plan["meals"] == []
    response = auth_client.post(f"/api/meal-plans/{plan['id']}/generate/")
    assert response.status_code == 200 and len(response.data["meals"]) == 28


def test_seed_demo_refuses_to_run_in_production(db):
    with override_settings(DEBUG=False), pytest.raises(CommandError, match="development"):
        call_command("seed_demo")
