from decimal import Decimal
from types import SimpleNamespace

import pytest

from apps.accounts.models import User
from apps.foods.models import Allergen, DietaryRestriction, Food
from apps.onboarding.models import SurveyResponse
from apps.onboarding.serializers import SurveyResponseSerializer

pytestmark = pytest.mark.django_db


@pytest.fixture
def survey_data():
    """A valid survey; allergens and restrictions come from the seeded reference lists."""
    apple = Food.objects.create(source=Food.Source.USDA, name="Apples, raw")
    return {
        "weight_change_importance": 4,
        "sex": "unspecified",
        "height_cm": "175.0",
        "weight_kg": "72.50",
        "activity_level": "moderate",
        "allergies": [Allergen.objects.get(code="peanuts").pk],
        "dietary_restrictions": [DietaryRestriction.objects.get(code="vegetarian").pk],
        "favorite_foods": [apple.pk],
        "meal_structure": [
            {
                "name": "Breakfast",
                "meal_type": "breakfast",
                "calories_min": 300,
                "calories_max": 500,
            }
        ],
        "planning_mode": "automatic",
    }


def serializer_for(user, data):
    return SurveyResponseSerializer(data=data, context={"request": SimpleNamespace(user=user)})


def test_survey_serializer_accepts_a_valid_survey(user, survey_data):
    serializer = serializer_for(user, survey_data)
    assert serializer.is_valid(), serializer.errors
    survey = serializer.save(user=user)
    assert survey.weight_kg == Decimal("72.50")
    assert [a.code for a in survey.allergies.all()] == ["peanuts"]
    assert survey.favorite_foods.count() == 1


def test_survey_serializer_rejects_importance_above_5(user, survey_data):
    serializer = serializer_for(user, {**survey_data, "taste_importance": 9})
    assert not serializer.is_valid()
    assert "taste_importance" in serializer.errors


def test_survey_cannot_use_another_users_custom_food(user, survey_data):
    other = User.objects.create_user(email="other@example.com", password="x")
    private = Food.objects.create(source=Food.Source.CUSTOM, owner=other, name="Secret sauce")
    serializer = serializer_for(user, {**survey_data, "favorite_foods": [private.pk]})
    assert not serializer.is_valid()
    assert "favorite_foods" in serializer.errors


def test_retaking_keeps_history_and_latest_is_current(user):
    for weight in ("80.00", "78.00"):
        SurveyResponse.objects.create(
            user=user,
            height_cm=175,
            weight_kg=weight,
            activity_level="moderate",
            planning_mode="manual",
        )
    assert user.survey_responses.count() == 2
    assert user.survey_responses.latest().weight_kg == Decimal("78.00")
