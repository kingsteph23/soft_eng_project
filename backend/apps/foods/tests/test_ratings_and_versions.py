"""Star ratings (plans learn taste), grouping versions of a food, and household portions."""

from datetime import date

import pytest

from apps.foods.models import Food, FoodPortion, Rating
from apps.foods.naming import best_portion, same_food_key
from apps.mealplans.generator import Generator, Options
from apps.onboarding.services import submit_survey

pytestmark = pytest.mark.django_db
WEEK = date(2026, 12, 7)
ANSWERS = {
    "weight_change_importance": 3,
    "muscle_change_importance": 1,
    "daily_vitamins_importance": 0,
    "new_foods_importance": 2,
    "taste_importance": 3,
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
    "planning_mode": "manual",
    "weight_direction": "maintain",
    "weekly_rate_kg": None,
}


# --- Ratings -------------------------------------------------------------------------------


def test_rate_and_unrate(auth_client, user, fndds_foods):
    burrito = fndds_foods["Burrito, chicken"]
    response = auth_client.put("/api/ratings/", {"food_id": burrito.pk, "stars": 5}, format="json")
    assert response.status_code == 200
    assert auth_client.get("/api/ratings/").json() == [
        {"food_id": burrito.pk, "recipe_id": None, "stars": 5}
    ]
    auth_client.put("/api/ratings/", {"food_id": burrito.pk, "stars": 0}, format="json")
    assert not Rating.objects.filter(user=user).exists()


def test_cannot_rate_another_users_food(auth_client, user):
    from apps.accounts.models import User

    other = User.objects.create_user(email="o@example.com", password="x")
    secret = Food.objects.create(source="custom", owner=other, name="Secret", calories_kcal=1)
    response = auth_client.put("/api/ratings/", {"food_id": secret.pk, "stars": 4}, format="json")
    assert response.status_code == 400


def test_one_star_is_never_suggested_and_five_stars_more_often(user, fndds_foods):
    survey = submit_survey(user, ANSWERS)
    burrito, pasta = (
        fndds_foods["Burrito, chicken"],
        fndds_foods["Pasta with tomato sauce, meatless"],
    )
    Rating.objects.create(user=user, food=burrito, stars=1)
    Rating.objects.create(user=user, food=pasta, stars=5)
    options = {o.key: o for o in Options(user, survey).options}
    assert f"f{burrito.pk}" not in options
    assert options[f"f{pasta.pk}"].weight > 1 and options[f"f{pasta.pk}"].favorite


def test_ratings_teach_the_kind_of_food(user, fndds_foods):
    """Rating one pasta dish highly makes other (unrated) pasta dishes likelier."""
    survey = submit_survey(user, ANSWERS)
    other_pasta = Food.objects.create(
        source="usda",
        usda_data_type="survey_fndds_food",
        name="Spaghetti with meat sauce",
        category="Pasta mixed dishes, excludes macaroni and cheese",
        calories_kcal=150,
    )
    before = next(o for o in Options(user, survey).options if o.food == other_pasta).weight
    Rating.objects.create(user=user, food=fndds_foods["Pasta with tomato sauce, meatless"], stars=5)
    after = next(o for o in Options(user, survey).options if o.food == other_pasta).weight
    assert after > before


# --- Versions of the same food: grouped, never merged ------------------------------------------


def test_same_food_key():
    assert same_food_key("Bananas, raw") == same_food_key("Banana, raw")
    assert same_food_key("Hot chocolate / cocoa, NFS") == same_food_key("Hot chocolate / cocoa")
    assert same_food_key("Pie, apple") != same_food_key("Pie, pumpkin")


def test_search_groups_versions_and_keeps_each_ones_nutrition(auth_client):
    sr = Food.objects.create(
        source="usda",
        usda_data_type="sr_legacy_food",
        name="Bananas, raw",
        calories_kcal=89,
        sugar_g=12,
    )
    fndds = Food.objects.create(
        source="usda",
        usda_data_type="survey_fndds_food",
        name="Banana, raw",
        calories_kcal=89,
        sugar_g=15,
    )
    Food.objects.create(
        source="usda", usda_data_type="survey_fndds_food", name="Banana chips", calories_kcal=519
    )
    data = auth_client.get("/api/foods/?search=banana").json()
    assert data["count"] == 2  # "Banana, raw" (2 versions) and "Banana chips"
    group = next(r for r in data["results"] if r["id"] == fndds.pk)
    assert [v["id"] for v in group["other_versions"]] == [sr.pk]
    assert group["other_versions"][0]["sugar_g"] == "12.00"  # nothing merged
    assert Food.objects.filter(pk__in=[sr.pk, fndds.pk]).count() == 2


def test_plans_count_versions_as_one_food(user):
    survey = submit_survey(user, ANSWERS)
    a = Food.objects.create(
        source="usda",
        usda_data_type="sr_legacy_food",
        name="Bananas, raw",
        category="Fruits and Fruit Juices",
        calories_kcal=89,
    )
    b = Food.objects.create(
        source="usda",
        usda_data_type="survey_fndds_food",
        name="Banana, raw",
        category="Bananas",
        calories_kcal=89,
    )
    survey.favorite_foods.set([a])
    options = {o.food.pk: o for o in Options(user, survey).options if o.food}
    assert options[a.pk].variety_key == options[b.pk].variety_key  # both kept, one for variety


# --- Household portions --------------------------------------------------------------------------


def test_best_portion():
    portions = [
        {"id": 1, "description": "Quantity not specified", "gram_weight": 290},
        {"id": 2, "description": "1 burrito", "gram_weight": 290},
        {"id": 3, "description": "1 cup", "gram_weight": 145},
    ]
    assert best_portion(portions, 290)["id"] == 2
    assert best_portion(portions, 435)["id"] == 2  # 1 1/2 burritos
    assert best_portion(portions, 145)["id"] == 3  # 1 cup, not 1/2 burrito
    assert best_portion(portions, 2000) is None  # show grams


def test_generated_items_remember_a_household_portion(user, fndds_foods):
    burrito = fndds_foods["Burrito, chicken"]
    FoodPortion.objects.create(food=burrito, description="1 burrito", gram_weight=300)
    survey = submit_survey(user, ANSWERS)
    generator = Generator(user, WEEK, survey, 2500, False)
    from apps.mealplans.generator import to_picks

    picks = [p for meal in generator.day(generator.slots()) for p in to_picks(meal)]
    measured = [p for p in picks if p.portion_id]
    assert measured  # e.g. "1 burrito", "1 cup" instead of grams only


def test_plan_items_include_the_foods_portions(auth_client, user, fndds_foods):
    from apps.mealplans.models import Meal, MealItem, MealPlan
    from common.weeks import local_today, week_start_of

    plan = MealPlan.objects.create(user=user, week_start=week_start_of(local_today(user.timezone)))
    meal = Meal.objects.create(plan=plan, day_of_week=0, name="Lunch")
    MealItem.objects.create(meal=meal, food=fndds_foods["Burrito, chicken"], quantity_g=300)
    item = auth_client.get("/api/meal-plans/week/").json()["meals"][0]["items"][0]
    assert item["food_portions"][0]["description"] == "Quantity not specified"
