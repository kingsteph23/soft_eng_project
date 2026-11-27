from datetime import date

import pytest
from django.db import IntegrityError, transaction

from apps.progress.models import Goal, GoalType, MaintenanceEstimate, WeightEntry

pytestmark = pytest.mark.django_db


def test_one_maintenance_estimate_per_week(user):
    MaintenanceEstimate.objects.create(user=user, week_start=date(2026, 11, 30), calories_kcal=2400)
    with pytest.raises(IntegrityError), transaction.atomic():
        MaintenanceEstimate.objects.create(
            user=user, week_start=date(2026, 11, 30), calories_kcal=2500
        )


def test_goal_history_is_kept_with_only_new_goals_active(user):
    old = Goal.objects.create(
        user=user, goal_type=GoalType.WEIGHT_CHANGE, horizon=Goal.Horizon.LONG_TERM, target_value=75
    )
    old.is_active = False
    old.save()
    Goal.objects.create(
        user=user, goal_type=GoalType.WEIGHT_CHANGE, horizon=Goal.Horizon.LONG_TERM, target_value=70
    )
    assert user.goals.count() == 2
    assert user.goals.filter(is_active=True).get().target_value == 70


def test_weight_history_newest_first(user):
    WeightEntry.objects.create(user=user, weight_kg="80.0", recorded_at="2026-11-01T12:00:00Z")
    WeightEntry.objects.create(user=user, weight_kg="79.0", recorded_at="2026-11-08T12:00:00Z")
    assert [str(w.weight_kg) for w in user.weight_entries.all()] == ["79.00", "80.00"]
