from datetime import date

import pytest
from django.db import IntegrityError, transaction

from apps.progress.models import Goal, GoalProgress, GoalType, MaintenanceEstimate, WeightEntry
from apps.progress.serializers import GoalSerializer

pytestmark = pytest.mark.django_db


def test_one_maintenance_estimate_per_week(user):
    MaintenanceEstimate.objects.create(user=user, week_start=date(2026, 11, 30), calories_kcal=2400)
    with pytest.raises(IntegrityError), transaction.atomic():
        MaintenanceEstimate.objects.create(
            user=user, week_start=date(2026, 11, 30), calories_kcal=2500
        )


def test_goal_history_is_kept_with_only_new_goals_active(user):
    old = Goal.objects.create(
        user=user,
        goal_type=GoalType.WEIGHT_CHANGE,
        horizon=Goal.Horizon.LONG_TERM,
        direction="lose",
        target_value=75,
    )
    old.is_active = False
    old.save()
    Goal.objects.create(
        user=user,
        goal_type=GoalType.WEIGHT_CHANGE,
        horizon=Goal.Horizon.LONG_TERM,
        direction="lose",
        target_value=70,
    )
    assert user.goals.count() == 2
    assert user.goals.filter(is_active=True).get().target_value == 70


def test_one_progress_row_per_goal_per_day_updated_in_place(user):
    goal = Goal.objects.create(user=user, goal_type=GoalType.DAILY_PROTEIN, horizon="daily")
    for value in (40, 65, 90):  # three recalculations on the same day (e.g. three check-offs)
        GoalProgress.objects.update_or_create(
            goal=goal, date=date(2026, 11, 30), defaults={"value": value}
        )
    assert goal.progress.count() == 1 and goal.progress.get().value == 90
    with pytest.raises(IntegrityError), transaction.atomic():
        GoalProgress.objects.create(goal=goal, date=date(2026, 11, 30), value=1)


def test_weight_history_newest_first(user):
    WeightEntry.objects.create(user=user, weight_kg="80.0", recorded_at="2026-11-01T12:00:00Z")
    WeightEntry.objects.create(user=user, weight_kg="79.0", recorded_at="2026-11-08T12:00:00Z")
    assert [str(w.weight_kg) for w in user.weight_entries.all()] == ["79.00", "80.00"]


@pytest.mark.parametrize(
    ("data", "valid"),
    [
        ({"direction": "lose", "weekly_rate_kg": "0.5"}, True),
        ({"direction": "lose", "weekly_rate_kg": "0.9"}, True),
        ({"direction": "lose", "weekly_rate_kg": "1.5"}, False),  # faster than 2 lb/week
        ({"direction": "gain", "weekly_rate_kg": "0.25"}, True),
        ({}, False),  # a weight goal needs a direction
    ],
)
def test_weight_goal_health_rules(data, valid):
    serializer = GoalSerializer(
        data={"goal_type": "weight_change", "horizon": "long_term", "target_value": "70", **data}
    )
    assert serializer.is_valid() is valid, serializer.errors


def test_direction_only_applies_to_weight_goals():
    serializer = GoalSerializer(
        data={"goal_type": "daily_protein", "horizon": "daily", "direction": "lose"}
    )
    assert not serializer.is_valid()
