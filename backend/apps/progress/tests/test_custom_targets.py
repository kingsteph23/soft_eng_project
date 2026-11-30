"""UC12: recommended targets (250-500 kcal change) and the user's own targets, within limits."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.onboarding.models import SurveyResponse
from apps.progress import services
from apps.progress.models import Goal, GoalType, MaintenanceEstimate
from common.weeks import local_today, week_start_of

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup(user):
    """A man, 80 kg, 180 cm, maintenance 2500 kcal, losing at the standard pace (500 kcal)."""
    SurveyResponse.objects.create(
        user=user,
        sex="male",
        height_cm=180,
        weight_kg=80,
        activity_level="moderate",
        planning_mode="manual",
    )
    user.weight_entries.create(weight_kg=80)
    MaintenanceEstimate.objects.create(
        user=user, week_start=week_start_of(local_today(user.timezone)), calories_kcal=2500
    )
    services.save_goals(
        user,
        [
            {
                "goal_type": GoalType.WEIGHT_CHANGE,
                "horizon": "long_term",
                "direction": "lose",
                "weekly_rate_kg": Decimal("0.45"),
            },
            {"goal_type": GoalType.DAILY_CALORIES, "horizon": "daily", "unit": "kcal"},
            {"goal_type": GoalType.DAILY_PROTEIN, "horizon": "daily", "unit": "g"},
        ],
    )
    return user


def goals_body(calories=None, protein=None, direction="lose"):
    return {
        "goals": [
            {
                "goal_type": "weight_change",
                "horizon": "long_term",
                "direction": direction,
                "weekly_rate_kg": "0.45" if direction != "maintain" else None,
                "importance": 3,
            },
            {
                "goal_type": "daily_calories",
                "horizon": "daily",
                "unit": "kcal",
                "importance": 3,
                "target_value": calories,
                "is_custom_target": calories is not None,
            },
            {
                "goal_type": "daily_protein",
                "horizon": "daily",
                "unit": "g",
                "importance": 3,
                "target_value": protein,
                "is_custom_target": protein is not None,
            },
        ]
    }


def test_recommendation_is_a_500_kcal_deficit(setup):
    target = Goal.objects.get(user=setup, goal_type="daily_calories", is_active=True)
    assert target.target_value == 2000 and not target.is_custom_target
    assert services.rate_for_calorie_change(500) == Decimal("0.45")
    assert services.rate_for_calorie_change(250) == Decimal("0.23")


def test_goals_page_reports_limits(auth_client, setup):
    data = auth_client.get("/api/goals/").data
    # Lowest: 2500 - 990 (0.9 kg/week); highest: 2500 + 1000. Protein 0.8-3.1 g/kg of 80 kg.
    assert data["calorie_target"] == {"recommended": 2000, "min": 1510, "max": 3500}
    assert data["protein_target"]["min"] == 64 and data["protein_target"]["max"] == 248
    assert data["weight_loss_blocked_reason"] is None


def test_user_can_set_their_own_targets(auth_client, setup):
    response = auth_client.put(
        "/api/goals/", goals_body(calories="1800", protein="150"), format="json"
    )
    assert response.status_code == 200, response.data
    calories = Goal.objects.get(user=setup, goal_type="daily_calories", is_active=True)
    assert calories.target_value == 1800 and calories.is_custom_target
    assert services.active_calorie_target(setup) == 1800


@pytest.mark.parametrize(
    ("calories", "protein"),
    [("1400", None), ("3600", None), (None, "50"), (None, "300")],
)
def test_own_targets_must_stay_inside_the_limits(auth_client, setup, calories, protein):
    response = auth_client.put("/api/goals/", goals_body(calories, protein), format="json")
    assert response.status_code == 400
    # Nothing changed: the old goals are still the active ones.
    assert (
        Goal.objects.get(user=setup, goal_type="daily_calories", is_active=True).target_value
        == 2000
    )


def test_no_deficit_when_weight_loss_is_not_allowed(auth_client, setup):
    SurveyResponse.objects.filter(user=setup).update(pregnant_or_breastfeeding=True)
    data = auth_client.get("/api/goals/").data
    assert data["calorie_target"]["min"] == 2500
    assert data["weight_loss_blocked_reason"]
    response = auth_client.put(
        "/api/goals/", goals_body("2200", direction="maintain"), format="json"
    )
    assert response.status_code == 400


def test_recommended_targets_follow_the_weekly_estimate(setup):
    week = week_start_of(local_today(setup.timezone))
    MaintenanceEstimate.objects.filter(user=setup).update(week_start=week - timedelta(days=7))
    MaintenanceEstimate.objects.create(user=setup, week_start=week, calories_kcal=2600)
    services.refresh_recommended_targets(setup)
    goal = Goal.objects.get(user=setup, goal_type="daily_calories", is_active=True)
    assert goal.target_value == 2100


def test_custom_targets_are_kept_when_the_estimate_changes(auth_client, setup):
    auth_client.put("/api/goals/", goals_body(calories="1900"), format="json")
    MaintenanceEstimate.objects.filter(user=setup).update(calories_kcal=2700)
    services.refresh_recommended_targets(setup)
    assert (
        Goal.objects.get(user=setup, goal_type="daily_calories", is_active=True).target_value
        == 1900
    )


def test_weight_entry_date_cannot_be_in_the_future(auth_client, setup):
    tomorrow = (timezone.now() + timedelta(days=1)).isoformat()
    response = auth_client.post(
        "/api/weights/", {"weight_kg": "79", "recorded_at": tomorrow}, format="json"
    )
    assert response.status_code == 400
    last_week = (timezone.now() - timedelta(days=7)).isoformat()
    response = auth_client.post(
        "/api/weights/", {"weight_kg": "81", "recorded_at": last_week}, format="json"
    )
    assert response.status_code == 201
