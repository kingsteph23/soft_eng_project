"""Business logic for onboarding. Controllers (views.py) call these; they never contain logic."""

from apps.accounts.models import User

from .models import SurveyResponse


def submit_survey(user: User, data: dict) -> SurveyResponse:
    """UC4 Take Dietary Survey (includes UC3 Select Planning Mode).

    Expected behaviour, from the design document:
    1. Save the answers as a new SurveyResponse.
    2. Copy the planning mode to user.planning_mode (UC3).
    3. Save the weight as the user's first WeightEntry (progress app).
    4. Create the user's initial Goals from the importance answers (progress app).
    5. Get an initial maintenance calorie estimate:
       progress.services.estimate_maintenance_calories(...).
    6. If automatic mode: generate this week's plan with
       mealplans.services.generate_week(user, week_start). Otherwise create a blank week.
    Do all of it in one database transaction (django.db.transaction.atomic).
    """
    raise NotImplementedError("UC4 Take Dietary Survey")
