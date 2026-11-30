"""UC4 meal structure, edited from Settings without retaking the survey."""

import pytest

from apps.onboarding.services import submit_survey

pytestmark = pytest.mark.django_db

BASE = {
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
    "planning_mode": "manual",
    "weight_direction": "maintain",
    "weekly_rate_kg": None,
}
LUNCH = {
    "name": "Lunch",
    "meal_type": "lunch",
    "calories_min": 500,
    "calories_max": 800,
    "groups": [{"group": "main", "min": 1, "max": 2}, {"group": "side", "min": 1, "max": 2}],
}


def test_standard_day_is_shown_until_customized(auth_client, user):
    submit_survey(user, BASE)
    data = auth_client.get("/api/survey/meal-structure/").json()
    assert data["is_custom"] is False
    assert [m["name"] for m in data["meal_structure"]] == ["Breakfast", "Lunch", "Dinner", "Snack"]
    assert data["meal_structure"][1]["groups"] == [
        {"group": "main", "min": 1, "max": 1},
        {"group": "side", "min": 0, "max": 2},
    ]
    assert {"value": "treat", "label": "Treat"} in data["group_choices"]


def test_user_can_set_and_reset_their_meal_structure(auth_client, user):
    submit_survey(user, BASE)
    response = auth_client.put(
        "/api/survey/meal-structure/", {"meal_structure": [LUNCH]}, format="json"
    )
    assert response.status_code == 200 and response.json()["is_custom"] is True
    assert user.survey_responses.get().meal_structure[0]["groups"][0]["max"] == 2
    response = auth_client.put("/api/survey/meal-structure/", {"meal_structure": []}, format="json")
    assert response.json()["is_custom"] is False


@pytest.mark.parametrize(
    "groups",
    [
        [{"group": "main", "min": 2, "max": 1}],  # min above max
        [{"group": "main", "min": 0, "max": 4}],  # more than 3
        [{"group": "main", "min": 0, "max": 0}],  # no food at all
        [{"group": "main", "min": 1, "max": 1}, {"group": "main", "min": 0, "max": 1}],  # twice
        [{"group": "pizza", "min": 1, "max": 1}],  # not a group
    ],
)
def test_invalid_groups_are_refused(auth_client, user, groups):
    submit_survey(user, BASE)
    response = auth_client.put(
        "/api/survey/meal-structure/",
        {"meal_structure": [LUNCH | {"groups": groups}]},
        format="json",
    )
    assert response.status_code == 400


def test_survey_needed_first(auth_client):
    response = auth_client.put(
        "/api/survey/meal-structure/", {"meal_structure": [LUNCH]}, format="json"
    )
    assert response.status_code == 400
