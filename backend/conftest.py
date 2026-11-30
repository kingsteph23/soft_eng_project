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


# (name, WWEIA category, kcal, protein, carbs, fat per 100 g, typical portion g, ingredients)
FNDDS_TEST_FOODS = [
    ("Burrito, chicken", "Burritos and tacos", 200, 11, 22, 7, 300, ["Cheese as ingredient"]),
    (
        "Pasta with tomato sauce, meatless",
        "Pasta mixed dishes, excludes macaroni and cheese",
        130,
        4,
        24,
        2,
        300,
        ["Pasta, cooked"],
    ),
    ("Chicken breast, roasted", "Chicken, whole pieces", 190, 29, 0, 7, 120, []),
    ("Tofu, baked", "Soy and meat-alternative products", 150, 16, 4, 8, 150, []),
    (
        "Peanut butter sandwich",
        "Peanut butter and jelly sandwiches",
        330,
        11,
        40,
        15,
        100,
        ["Peanut butter", "Bread, white"],
    ),
    ("Oatmeal, made with water", "Oatmeal", 70, 2.5, 12, 1.5, 240, []),
    ("Egg omelet", "Eggs and omelets", 150, 10, 2, 11, 120, ["Egg, whole"]),
    ("Rice, white, cooked", "Rice", 130, 3, 28, 0, 160, []),
    ("Broccoli, cooked", "Broccoli", 35, 2, 7, 0, 90, []),
    ("Banana, raw", "Bananas", 89, 1, 23, 0, 120, []),
    ("Yogurt, Greek, plain", "Yogurt, Greek", 60, 10, 4, 0, 170, []),
    ("Almonds", "Nuts and seeds", 580, 21, 21, 50, 30, []),
    ("Peanuts, roasted", "Nuts and seeds", 585, 24, 21, 50, 30, []),
    ("Soy milk", "Plant-based milk", 45, 3, 4, 2, 245, []),
    ("Cookie, chocolate chip", "Cookies and brownies", 480, 5, 65, 22, 30, []),
    ("Apple pie filling", "Other fruits and fruit salads", 100, 0, 26, 0, 100, []),
    ("Ketchup", "Tomato-based condiments", 100, 1, 26, 0, 15, []),
]


@pytest.fixture
def fndds_foods(db):
    """A tiny FNDDS-style food database: one or two foods per meal role, with portions and
    ingredient lists, like the real import."""
    from apps.foods.models import Food, FoodIngredient, FoodPortion

    foods = {}
    for i, (name, category, kcal, protein, carbs, fat, grams, ingredients) in enumerate(
        FNDDS_TEST_FOODS
    ):
        food = Food.objects.create(
            source=Food.Source.USDA,
            usda_data_type="survey_fndds_food",
            fdc_id=9_000_000 + i,
            name=name,
            category=category,
            calories_kcal=kcal,
            protein_g=protein,
            carbs_g=carbs,
            fat_g=fat,
        )
        FoodPortion.objects.create(
            food=food, description="Quantity not specified", gram_weight=grams
        )
        for position, text in enumerate(ingredients):
            FoodIngredient.objects.create(
                food=food, description=text, gram_weight=50, position=position
            )
        foods[name] = food
    return foods
