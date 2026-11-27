from datetime import date

import pytest
from django.db import IntegrityError, transaction

from apps.mealplans.models import MealPlan
from apps.mealplans.services import get_or_create_week_plan

pytestmark = pytest.mark.django_db


def test_week_plan_is_created_once_per_week(user):
    first = get_or_create_week_plan(user, date(2026, 11, 30))
    again = get_or_create_week_plan(user, date(2026, 11, 30))
    assert first.pk == again.pk


def test_week_must_start_on_monday(user):
    with pytest.raises(ValueError):
        get_or_create_week_plan(user, date(2026, 12, 1))  # a Tuesday


def test_many_weekly_presets_allowed_but_a_preset_has_no_week(user):
    MealPlan.objects.create(user=user, is_preset=True, name="Cutting week")
    MealPlan.objects.create(user=user, is_preset=True, name="Bulking week")
    with pytest.raises(IntegrityError), transaction.atomic():
        MealPlan.objects.create(user=user, is_preset=True, week_start=date(2026, 11, 30))
