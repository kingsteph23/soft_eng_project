"""Business logic for UC3 Select Planning Mode and UC4 Take Dietary Survey."""

from decimal import Decimal

from django.db import transaction

from apps.accounts.models import User
from common.health import age_on
from common.weeks import local_today, week_start_of

from .models import SurveyResponse

M2M_FIELDS = (
    "allergies",
    "dietary_restrictions",
    "avoided_ingredients",
    "favorite_foods",
    "available_foods",
)


@transaction.atomic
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

    Retaking the survey replaces the active goals (the old ones are kept as history) and, in
    automatic mode, regenerates the days of this week where nothing is checked off yet.
    """
    from apps.mealplans import services as mealplans
    from apps.progress import services as progress
    from apps.progress.models import MaintenanceEstimate

    data = dict(data)
    direction = data.pop("weight_direction", "maintain")
    weekly_rate_kg = data.pop("weekly_rate_kg", None)
    links = {name: data.pop(name, []) for name in M2M_FIELDS}

    # 1. Save the answers
    survey = SurveyResponse.objects.create(user=user, **data)
    for name, values in links.items():
        getattr(survey, name).set(values)

    # 2. UC3 planning mode
    user.planning_mode = survey.planning_mode
    user.save(update_fields=["planning_mode"])

    # 3. The survey's weight is a weight entry (only when it changed, on a retake)
    if progress.latest_weight_kg(user) != survey.weight_kg:
        from apps.progress.models import WeightEntry

        WeightEntry.objects.create(user=user, weight_kg=survey.weight_kg)

    # 5. Maintenance estimate for this week (before goals: the calorie goal needs it)
    today = local_today(user.timezone)
    week_start = week_start_of(today)
    age = age_on(user.date_of_birth, today) if user.date_of_birth else 30
    kcal = progress.estimate_maintenance_calories(
        age=age,
        sex=survey.sex,
        height_cm=Decimal(survey.height_cm),
        weight_kg=Decimal(survey.weight_kg),
        activity_level=survey.activity_level,
    )
    MaintenanceEstimate.objects.update_or_create(
        user=user, week_start=week_start, defaults={"calories_kcal": kcal}
    )

    # 4. Goals from the importance answers (health rules checked by the serializer, and again here)
    goals = progress.goals_from_survey(
        user, survey, direction=direction, weekly_rate_kg=weekly_rate_kg
    )
    try:
        progress.check_weight_goal_allowed(user, goals, survey)
    except ValueError:
        # Should never happen (the serializer already refused it); fall back to "maintain".
        for goal in goals:
            if goal.get("direction") == "lose":
                goal["direction"], goal["weekly_rate_kg"] = "maintain", None
    progress.save_goals(user, goals)

    # 6. This week's plan
    if user.planning_mode == User.PlanningMode.AUTOMATIC:
        mealplans.generate_week(user, week_start)
    else:
        mealplans.get_or_create_week_plan(user, week_start)
    progress.recalculate(user)
    return survey


# Calorie share of each meal in the standard day (same as the plan generator's default).
STANDARD_DAY = [
    ("Breakfast", "breakfast", 0.25),
    ("Lunch", "lunch", 0.32),
    ("Dinner", "dinner", 0.33),
    ("Snack", "snack", 0.10),
]


def default_meal_structure(user: User) -> list[dict]:
    """The standard day written out as an editable meal structure: each meal's calorie range
    (its share of the user's daily target, +/- 15%) and its default groups."""
    from apps.foods.roles import DEFAULT_GROUPS
    from apps.progress.services import active_calorie_target

    target = active_calorie_target(user) or 2000
    meals = []
    for name, meal_type, share in STANDARD_DAY:
        kcal = target * share
        meals.append(
            {
                "name": name,
                "meal_type": meal_type,
                "calories_min": int(round(kcal * 0.85 / 10) * 10),
                "calories_max": int(round(kcal * 1.15 / 10) * 10),
                "groups": [
                    {"group": group, "min": low, "max": high}
                    for group, low, high in DEFAULT_GROUPS[meal_type]
                ],
            }
        )
    return meals


def meal_structure_info(user: User) -> dict:
    """The user's meal structure as the plan generator will use it, plus the choices for an
    editor: their own (is_custom) or the standard day."""
    from apps.foods.roles import DEFAULT_GROUPS, GROUPS, MAX_PER_GROUP

    survey = user.survey_responses.order_by("-created_at").first()
    custom = bool(survey and survey.meal_structure)
    return {
        "is_custom": custom,
        "meal_structure": survey.meal_structure if custom else default_meal_structure(user),
        "group_choices": [{"value": code, "label": label} for code, label in GROUPS.items()],
        "default_groups": {
            meal_type: [{"group": g, "min": low, "max": high} for g, low, high in groups]
            for meal_type, groups in DEFAULT_GROUPS.items()
        },
        "max_per_group": MAX_PER_GROUP,
    }


def save_meal_structure(user: User, meal_structure: list[dict]) -> SurveyResponse:
    """Change the meal structure without retaking the survey (an empty list = standard day).
    Applies to plans generated from now on."""
    survey = user.survey_responses.order_by("-created_at").first()
    if survey is None:
        raise ValueError("Take the dietary survey first.")
    survey.meal_structure = meal_structure
    survey.save(update_fields=["meal_structure"])
    return survey
