"""Business logic for goals and progress.

`recalculate(user)` is UC13. It is triggered by UC9 Log Eaten Food, UC12 Update Goals,
UC14 Record Body Weight and UC5 Run Weekly Plan Update: those services call it; nothing
else should duplicate its logic.
"""

from datetime import date
from decimal import Decimal

from apps.accounts.models import User

from .models import Goal, MaintenanceEstimate, WeightEntry


def recalculate(user: User) -> None:
    """UC13 Recalculate Progress.

    Uses the nutrition of checked-off foods only (mealplans.MealItem.checked_at is set), the
    user's weight entries, active goals and the latest MaintenanceEstimate. Saves one
    GoalProgress row per active goal: update_or_create(goal=..., date=<user's local today>).
    Keep it fast: it runs inside user requests (NFR 4 s).
    """
    raise NotImplementedError("UC13 Recalculate Progress")


def estimate_maintenance_calories(
    *, age: int, sex: str, height_cm: Decimal, weight_kg: Decimal, activity_level: str
) -> int:
    """Initial maintenance calorie estimate from the survey (UC4).

    `age` comes from common.health.age_on(user.date_of_birth, today), not from the survey.
    A standard choice is the Mifflin-St Jeor equation times an activity factor. Document the
    formula and its source in the code when you implement it. Any calorie TARGET derived from
    this must go through common.health.safe_calorie_target (never below the floor).
    """
    raise NotImplementedError("Maintenance calorie estimate")


def update_maintenance_estimate(user: User, ended_week_start: date) -> MaintenanceEstimate:
    """UC5: refine the estimate from the week that just ended (eaten calories vs weight change)
    and save it as the estimate for the new week."""
    raise NotImplementedError("UC5 weekly maintenance estimate update")


def record_weight(user: User, weight_kg: Decimal) -> WeightEntry:
    """UC14 Record Body Weight: save the entry, then recalculate(user)."""
    raise NotImplementedError("UC14 Record Body Weight")


def update_goals(user: User, goals: list[dict]) -> list[Goal]:
    """UC12 Update Goals: mark current goals inactive, save the new ones with the current date
    and time, then recalculate(user). Future automatic plans use the new goals."""
    raise NotImplementedError("UC12 Update Goals")


def goals_page(user: User) -> dict:
    """UC10 View Goals and Progress: data for GoalsPageSerializer, including one random
    GoalBenefit for one of the user's active goal types."""
    raise NotImplementedError("UC10 View Goals and Progress")


def calendar(user: User, start: date, end: date) -> dict:
    """UC11 View Progress Calendar: data for CalendarSerializer.
    Uses mealplans.services.completed_days(user, start, end)."""
    raise NotImplementedError("UC11 View Progress Calendar")
