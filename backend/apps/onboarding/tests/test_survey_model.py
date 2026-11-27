from decimal import Decimal

import pytest

from apps.onboarding.models import SurveyResponse
from apps.onboarding.serializers import SurveyResponseSerializer

pytestmark = pytest.mark.django_db

VALID_SURVEY = {
    "weight_change_importance": 4,
    "age": 21,
    "sex": "unspecified",
    "height_cm": "175.0",
    "weight_kg": "72.50",
    "activity_level": "moderate",
    "allergies": ["peanuts"],
    "meal_structure": [{"name": "Breakfast", "calories_min": 300, "calories_max": 500}],
    "planning_mode": "automatic",
}


def test_survey_serializer_accepts_a_valid_survey(user):
    serializer = SurveyResponseSerializer(data=VALID_SURVEY)
    assert serializer.is_valid(), serializer.errors
    survey = serializer.save(user=user)
    assert survey.weight_kg == Decimal("72.50")
    assert user.survey_responses.count() == 1


def test_survey_serializer_rejects_importance_above_5():
    serializer = SurveyResponseSerializer(data={**VALID_SURVEY, "taste_importance": 9})
    assert not serializer.is_valid()
    assert "taste_importance" in serializer.errors


def test_retaking_keeps_history_and_latest_is_current(user):
    for weight in ("80.00", "78.00"):
        SurveyResponse.objects.create(
            user=user,
            age=21,
            height_cm=175,
            weight_kg=weight,
            activity_level="moderate",
            planning_mode="manual",
        )
    assert user.survey_responses.count() == 2
    assert user.survey_responses.latest().weight_kg == Decimal("78.00")
