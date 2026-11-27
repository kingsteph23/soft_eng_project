"""UC5 Run Weekly Plan Update: who is due, run-twice safety, failures retried next hour."""

from datetime import UTC, date, datetime

import pytest

from apps.accounts.models import User
from apps.mealplans.models import MealPlan
from apps.scheduling import services

pytestmark = pytest.mark.django_db

MONDAY = date(2026, 11, 30)
# 06:30 UTC on Monday = 01:30 in New York (inside the window), 22:30 Sunday in Los Angeles.
INSIDE_NY_WINDOW = datetime(2026, 11, 30, 6, 30, tzinfo=UTC)


@pytest.fixture
def steps_done_elsewhere(monkeypatch):
    """Stand-ins for the steps other apps will implement, recording what was called."""
    calls = []
    monkeypatch.setattr(
        services.progress_services,
        "update_maintenance_estimate",
        lambda user, week: calls.append(("estimate", user.pk, week)),
    )
    monkeypatch.setattr(
        services.progress_services, "recalculate", lambda user: calls.append(("recalc", user.pk))
    )
    monkeypatch.setattr(
        services.mealplan_services,
        "generate_week",
        lambda user, week: calls.append(("generate", user.pk, week)),
    )
    return calls


def make_user(email, tz, mode=User.PlanningMode.MANUAL):
    return User.objects.create_user(email=email, password="x", timezone=tz, planning_mode=mode)


def test_only_users_inside_their_local_window_are_due():
    ny = make_user("ny@example.com", "America/New_York")
    make_user("la@example.com", "America/Los_Angeles")
    due = services.users_due(INSIDE_NY_WINDOW)
    assert [(u.pk, week) for u, week in due] == [(ny.pk, MONDAY)]


def test_manual_user_gets_a_blank_week_and_is_marked_processed(steps_done_elsewhere):
    ny = make_user("ny@example.com", "America/New_York")
    summary = services.run_weekly_update(INSIDE_NY_WINDOW)

    assert summary.processed == 1 and not summary.failed
    assert MealPlan.objects.filter(user=ny, week_start=MONDAY, is_preset=False).exists()
    ny.refresh_from_db()
    assert ny.last_processed_week == MONDAY
    assert ("estimate", ny.pk, date(2026, 11, 23)) in steps_done_elsewhere  # the week that ended


def test_automatic_user_gets_a_generated_week(steps_done_elsewhere):
    auto = make_user("auto@example.com", "America/New_York", User.PlanningMode.AUTOMATIC)
    services.run_weekly_update(INSIDE_NY_WINDOW)
    assert ("generate", auto.pk, MONDAY) in steps_done_elsewhere


def test_running_twice_processes_once(steps_done_elsewhere):
    make_user("ny@example.com", "America/New_York")
    first = services.run_weekly_update(INSIDE_NY_WINDOW)
    second = services.run_weekly_update(INSIDE_NY_WINDOW)
    assert first.processed == 1
    assert second.due == 0 and second.processed == 0
    assert sum(1 for call in steps_done_elsewhere if call[0] == "recalc") == 1


def test_a_failure_is_logged_and_retried_on_the_next_run(steps_done_elsewhere, monkeypatch):
    ny = make_user("ny@example.com", "America/New_York")
    other = make_user("other@example.com", "America/Toronto")

    def broken_recalculate(user):
        if user.pk == ny.pk:
            raise RuntimeError("boom")

    monkeypatch.setattr(services.progress_services, "recalculate", broken_recalculate)
    summary = services.run_weekly_update(INSIDE_NY_WINDOW)

    assert summary.failed == [ny.pk] and summary.processed == 1  # the other user still ran
    ny.refresh_from_db()
    other.refresh_from_db()
    assert ny.last_processed_week is None  # not marked, so the next hourly run retries
    assert other.last_processed_week == MONDAY
    assert not MealPlan.objects.filter(user=ny).exists()  # failed run left nothing half-done
