"""The automatic plan generator: categories, the user's meal groups, safety and the target."""

from datetime import date

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.foods.models import Allergen, DietaryRestriction, Recipe, RecipeIngredient
from apps.mealplans.generator import Generator, Options
from apps.mealplans.models import MealItem
from apps.mealplans.services import generate_week
from apps.onboarding.services import submit_survey
from apps.progress import services as progress
from apps.progress.models import GoalType
from common.weeks import local_today, week_start_of

pytestmark = pytest.mark.django_db
WEEK = date(2026, 12, 7)
SIDE_ROLES = ("vegetable", "fruit", "grain", "dairy")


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


def planned_names(user):
    return set(MealItem.objects.filter(meal__plan__user=user).values_list("food__name", flat=True))


def day_kcal(user, day=0):
    items = MealItem.objects.filter(meal__plan__user=user, meal__day_of_week=day)
    return sum(float(i.food.calories_kcal) * float(i.quantity_g) / 100 for i in items)


def test_days_land_close_to_the_calorie_target(user, fndds_foods):
    submit_survey(user, answers())
    target = progress.active_calorie_target(user)
    for day in range(7):
        assert abs(day_kcal(user, day) - target) <= target * 0.05


def test_dishes_and_sides_are_used_and_non_foods_never(user, fndds_foods):
    submit_survey(user, answers())
    names = planned_names(user)
    assert {"Burrito, chicken", "Pasta with tomato sauce, meatless"} & names  # whole dishes
    assert not {"Ketchup", "Apple pie filling", "Cookie, chocolate chip"} & names


def test_allergies_are_checked_in_the_ingredient_list(user, fndds_foods):
    milk = Allergen.objects.get(code="milk")
    submit_survey(user, answers(allergies=[milk]))
    names = planned_names(user)
    # The burrito's name says nothing about milk; its ingredient list has cheese.
    assert names
    assert "Burrito, chicken" not in names and "Yogurt, Greek, plain" not in names


def test_vegan_plans_have_no_animal_foods(user, fndds_foods):
    vegan = DietaryRestriction.objects.get(code="vegan")
    submit_survey(user, answers(dietary_restrictions=[vegan]))
    names = planned_names(user)
    assert names
    animal = {"Burrito, chicken", "Chicken breast, roasted", "Egg omelet", "Yogurt, Greek, plain"}
    assert not animal & names


def test_users_meal_groups_and_ranges_are_followed(user, fndds_foods):
    lunch = {
        "name": "Lunch",
        "meal_type": "lunch",
        "calories_min": 600,
        "calories_max": 900,
        "groups": [{"group": "main", "min": 1, "max": 2}, {"group": "side", "min": 1, "max": 2}],
    }
    dessert = {
        "name": "Dessert",
        "meal_type": "snack",
        "calories_min": 100,
        "calories_max": 250,
        "groups": [{"group": "treat", "min": 1, "max": 1}],
    }
    survey = submit_survey(user, answers(meal_structure=[lunch, dessert]))
    generator = Generator(user, WEEK, survey, 1200, False)
    slots = generator.slots()
    for _ in range(7):
        lunch_choices, dessert_choices = generator.day(slots)
        mains = [c for c in lunch_choices if c.option.role == "main"]
        sides = [c for c in lunch_choices if c.option.role in SIDE_ROLES]
        assert 1 <= len(mains) <= 2 and 1 <= len(sides) <= 2
        assert [c.option.role for c in dessert_choices] == ["treat"]  # treats only when asked


def test_portions_stay_reasonable(user, fndds_foods):
    survey = submit_survey(user, answers())
    generator = Generator(user, WEEK, survey, progress.active_calorie_target(user), False)
    slots = generator.slots()
    for _ in range(7):
        for meal in generator.day(slots):
            assert all(0.4 <= c.mult <= 2.5 for c in meal)


def test_meal_macro_ranges_are_respected(user, fndds_foods):
    structure = [
        {
            "name": "Lunch",
            "meal_type": "lunch",
            "calories_min": 500,
            "calories_max": 900,
            "protein_g_min": 40,
        },
        {"name": "Dinner", "meal_type": "dinner", "calories_min": 500, "calories_max": 900},
    ]
    submit_survey(user, answers(meal_structure=structure))
    lunch = MealItem.objects.filter(meal__plan__user=user, meal__day_of_week=0, meal__name="Lunch")
    protein = sum(float(i.food.protein_g) * float(i.quantity_g) / 100 for i in lunch)
    assert protein >= 36  # best effort; portions are rounded to 5 g


def test_plans_use_the_users_own_calorie_target(user, fndds_foods):
    submit_survey(user, answers())
    goal = user.goals.get(is_active=True, goal_type=GoalType.DAILY_CALORIES)
    goal.target_value, goal.is_custom_target = 2000, True
    goal.save()
    generate_week(user, week_start_of(local_today(user.timezone)))
    assert abs(day_kcal(user) - 2000) <= 100


def test_admins_can_exclude_a_food_from_plans(user, fndds_foods):
    burrito = fndds_foods["Burrito, chicken"]
    burrito.exclude_from_plans = True
    burrito.save()
    survey = submit_survey(user, answers())
    assert f"f{burrito.pk}" not in {o.key for o in Options(user, survey).options}


def test_recipes_can_be_suggested_as_main_dishes(user, fndds_foods):
    recipe = Recipe.objects.create(owner=user, name="Chicken rice bowl", servings=2)
    chicken, rice = fndds_foods["Chicken breast, roasted"], fndds_foods["Rice, white, cooked"]
    RecipeIngredient.objects.create(recipe=recipe, food=chicken, quantity_g=300)
    RecipeIngredient.objects.create(recipe=recipe, food=rice, quantity_g=400)
    survey = submit_survey(user, answers())
    option = next(o for o in Options(user, survey).options if o.recipe == recipe)
    assert option.role == "main" and option.meals == ("lunch", "dinner")
    assert round(option.kcal) == round((190 * 3 + 130 * 4) / 2)  # per serving


def test_generator_uses_current_goal_importance(user, fndds_foods):
    survey = submit_survey(user, answers(new_foods_importance=5))
    before = Generator(user, WEEK, survey, 2500, False).repeat_penalty
    user.goals.filter(goal_type=GoalType.NEW_FOODS).update(is_active=False)  # removed in UC12
    after = Generator(user, WEEK, survey, 2500, False).repeat_penalty
    assert before > after == 1


def test_generate_endpoint_creates_a_new_plan(auth_client, user, fndds_foods):
    submit_survey(user, answers(planning_mode="manual"))
    plan = auth_client.get("/api/meal-plans/week/").data
    assert plan["meals"] == []
    response = auth_client.post(f"/api/meal-plans/{plan['id']}/generate/")
    assert response.status_code == 200 and len(response.data["meals"]) == 28


def test_seed_demo_refuses_to_run_in_production(db):
    with override_settings(DEBUG=False), pytest.raises(CommandError, match="development"):
        call_command("seed_demo")
