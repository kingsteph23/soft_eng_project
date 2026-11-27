"""UC5 Run Weekly Plan Update.

The scheduler container (supercronic) runs `manage.py run_weekly_update` at the start of every
hour. Each run processes only users who are inside their rollover window, Monday 00:00-04:00
in their OWN timezone, and whose new week has not been processed yet. So:
- each user's week rolls over shortly after their local Sunday midnight;
- if a run fails or the server was down, the next hourly run inside the window retries;
- running it twice is harmless (user.last_processed_week, checked under a row lock);
- one user's failure never stops the others.

Implemented here: the orchestration. The steps it calls (calorie estimate, plan generation,
progress) are implemented in their own apps.
"""

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.mealplans import services as mealplan_services
from apps.progress import services as progress_services
from common.weeks import is_in_rollover_window, local_now, week_start_of

logger = logging.getLogger(__name__)


@dataclass
class RunSummary:
    due: int = 0
    processed: int = 0
    skipped: int = 0
    failed: list[int] = field(default_factory=list)


def users_due(now: datetime) -> list[tuple[User, date]]:
    """Users inside their rollover window whose new week has not been processed yet."""
    due = []
    for user in User.objects.filter(is_active=True).only("id", "timezone", "last_processed_week"):
        local = local_now(user.timezone, now)
        if is_in_rollover_window(local):
            new_week = week_start_of(local.date())
            if user.last_processed_week != new_week:
                due.append((user, new_week))
    return due


def process_user_week(user_id: int, new_week_start: date) -> bool:
    """Run UC5 for one user. Returns False if another run already processed this week."""
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user_id)
        if user.last_processed_week == new_week_start:
            return False

        ended_week_start = new_week_start - timedelta(days=7)
        progress_services.update_maintenance_estimate(user, ended_week_start)
        if user.planning_mode == User.PlanningMode.AUTOMATIC:
            mealplan_services.generate_week(user, new_week_start)
        else:
            mealplan_services.get_or_create_week_plan(user, new_week_start)
        progress_services.recalculate(user)

        user.last_processed_week = new_week_start
        user.save(update_fields=["last_processed_week"])
    return True


def run_weekly_update(now: datetime | None = None) -> RunSummary:
    now = now or timezone.now()
    summary = RunSummary()
    for user, new_week in users_due(now):
        summary.due += 1
        try:
            if process_user_week(user.pk, new_week):
                summary.processed += 1
            else:
                summary.skipped += 1
        except Exception:
            # Logged and left unprocessed, so the next hourly run inside the window retries.
            logger.exception("Weekly update failed for user %s (week %s)", user.pk, new_week)
            summary.failed.append(user.pk)
    return summary
