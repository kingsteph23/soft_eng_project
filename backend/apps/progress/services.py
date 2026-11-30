"""Business logic for goals and progress (UC10-UC14) and the calorie estimates (UC4, UC5).

Every calorie TARGET goes through common.health.safe_calorie_target, so the app never plans
below the calorie floor, and weight-loss goals follow the rules in common/health.py.
"""

import random
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from common.health import (
    MAX_WEIGHT_LOSS_KG_PER_WEEK,
    PROTEIN_MUSCLE_G_PER_KG,
    PROTEIN_RDA_G_PER_KG,
    RECOMMENDED_CALORIE_CHANGE_KCAL,
    age_on,
    calorie_target_limits,
    protein_target_limits,
    safe_calorie_target,
    weight_loss_blocked_reason,
)
from common.weeks import local_today, week_start_of

from .models import (
    Goal,
    GoalBenefit,
    GoalProgress,
    GoalType,
    MaintenanceEstimate,
    NutrientTarget,
    WeightEntry,
)

# Energy in 1 kg of body weight change. The common rule of thumb (3,500 kcal per lb) gives
# about 7,700 kcal per kg. It is an approximation: real weight change also involves water and
# adaptation, which is why the weekly update (UC5) corrects the estimate from real data.
KCAL_PER_KG = 7700

# Activity multipliers used with Mifflin-St Jeor to estimate total daily energy expenditure.
# These are the widely used standard factors (sedentary 1.2 ... very active 1.9).
ACTIVITY_FACTORS = {
    "sedentary": Decimal("1.2"),
    "light": Decimal("1.375"),
    "moderate": Decimal("1.55"),
    "active": Decimal("1.725"),
    "very_active": Decimal("1.9"),
}

# UC5: how far one week of real data may move the estimate, so one unusual week (missed
# check-offs, water weight) cannot swing the plan.
WEEKLY_ESTIMATE_WEIGHT = Decimal("0.25")  # share of the new observation in the new estimate
MAX_WEEKLY_ESTIMATE_CHANGE_KCAL = 150
MIN_LOGGED_DAYS_FOR_UPDATE = 4


def _q(value: Decimal, places: str = "0.01") -> Decimal:
    return Decimal(value).quantize(Decimal(places), rounding=ROUND_HALF_UP)


# --- Calorie estimates (UC4, UC5) -------------------------------------------------------------


def estimate_maintenance_calories(
    *, age: int, sex: str, height_cm: Decimal, weight_kg: Decimal, activity_level: str
) -> int:
    """Initial maintenance calorie estimate from the survey (UC4).

    Mifflin-St Jeor equation (Mifflin MD et al., "A new predictive equation for resting energy
    expenditure in healthy individuals", Am J Clin Nutr 1990;51:241-247), the equation the
    Academy of Nutrition and Dietetics found most accurate for healthy adults:
        resting kcal = 10 x weight(kg) + 6.25 x height(cm) - 5 x age + s
        s = +5 for men, -161 for women; for "prefer not to say" the average of the two (-78).
    Then multiplied by the activity factor above.
    """
    sex_constant = {"male": 5, "female": -161}.get(sex, -78)
    resting = (
        10 * Decimal(weight_kg) + Decimal("6.25") * Decimal(height_cm) - 5 * age + sex_constant
    )
    return int(_q(resting * ACTIVITY_FACTORS[activity_level], "1"))


def latest_maintenance(user: User) -> MaintenanceEstimate | None:
    return user.maintenance_estimates.order_by("-week_start").first()


def active_weight_goal(user: User) -> Goal | None:
    return user.goals.filter(is_active=True, goal_type=GoalType.WEIGHT_CHANGE).first()


def latest_weight_kg(user: User) -> Decimal | None:
    entry = user.weight_entries.order_by("-recorded_at").first()
    return entry.weight_kg if entry else None


def latest_survey(user: User):
    return user.survey_responses.order_by("-created_at").first()


def calorie_target(user: User, maintenance_kcal: int | None = None) -> int | None:
    """Daily calorie target: maintenance, minus/plus the weekly weight-change rate, never below
    the calorie floor (common.health.safe_calorie_target)."""
    if maintenance_kcal is None:
        estimate = latest_maintenance(user)
        if estimate is None:
            return None
        maintenance_kcal = estimate.calories_kcal
    survey = latest_survey(user)
    sex = survey.sex if survey else "unspecified"
    goal = active_weight_goal(user)
    adjustment = 0
    if goal and goal.weekly_rate_kg and goal.direction != Goal.Direction.MAINTAIN:
        daily = int(round(goal.weekly_rate_kg * KCAL_PER_KG / 7 / 50)) * 50  # nearest 50 kcal
        adjustment = -daily if goal.direction == Goal.Direction.LOSE else daily
    return safe_calorie_target(maintenance_kcal + adjustment, sex)


def rate_for_calorie_change(kcal_per_day: int) -> Decimal:
    """Weekly weight change (kg) that a daily calorie change corresponds to (7,700 kcal/kg)."""
    return _q(Decimal(kcal_per_day) * 7 / KCAL_PER_KG)


def default_weekly_rate(direction: str) -> Decimal | None:
    """The starting suggestion: a 500 kcal/day deficit to lose, 250 kcal/day surplus to gain."""
    low, high = RECOMMENDED_CALORIE_CHANGE_KCAL
    if direction == Goal.Direction.LOSE:
        return rate_for_calorie_change(high)
    if direction == Goal.Direction.GAIN:
        return rate_for_calorie_change(low)
    return None


def weight_loss_blocked(user: User) -> str | None:
    survey = latest_survey(user)
    weight = latest_weight_kg(user) or (survey.weight_kg if survey else None)
    if survey is None or weight is None:
        return None
    return weight_loss_blocked_reason(
        weight_kg=weight,
        height_cm=survey.height_cm,
        pregnant_or_breastfeeding=survey.pregnant_or_breastfeeding,
    )


def target_limits(user: User) -> dict:
    """UC12: recommended daily calorie and protein targets, and the range a user may choose
    their own in (common.health.calorie_target_limits / protein_target_limits)."""
    estimate = latest_maintenance(user)
    survey = latest_survey(user)
    weight = latest_weight_kg(user)
    calories = {"recommended": calorie_target(user), "min": None, "max": None}
    if estimate:
        low, high = calorie_target_limits(
            estimate.calories_kcal,
            survey.sex if survey else "unspecified",
            loss_blocked=weight_loss_blocked(user) is not None,
        )
        calories |= {"min": low, "max": high}
    protein = {"recommended": protein_target_g(user), "min": None, "max": None}
    if weight:
        low, high = protein_target_limits(weight)
        protein |= {"min": low, "max": high}
    return {"calorie_target": calories, "protein_target": protein}


def active_calorie_target(user: User) -> int | None:
    """The calorie target plans are built for: the user's own if they set one, otherwise the
    recommended one. Always at least the calorie floor."""
    goal = user.goals.filter(is_active=True, goal_type=GoalType.DAILY_CALORIES).first()
    if goal and goal.target_value:
        survey = latest_survey(user)
        return safe_calorie_target(int(goal.target_value), survey.sex if survey else "unspecified")
    return calorie_target(user)


def refresh_recommended_targets(user: User) -> None:
    """Keep recommended calorie/protein targets current (after a new estimate, weight or goal).
    Targets the user typed themselves are left alone."""
    for goal in user.goals.filter(
        is_active=True,
        is_custom_target=False,
        goal_type__in=(GoalType.DAILY_CALORIES, GoalType.DAILY_PROTEIN),
    ):
        value = (
            calorie_target(user)
            if goal.goal_type == GoalType.DAILY_CALORIES
            else protein_target_g(user)
        )
        if value is not None and goal.target_value != value:
            goal.target_value = value
            goal.save(update_fields=["target_value"])


def protein_target_g(user: User) -> int | None:
    """Daily protein: 1.4-2.0 g/kg (ISSN) when muscle matters to the user (importance 3+),
    otherwise the adult RDA of 0.8 g/kg. Uses the low end of the ISSN range."""
    weight = latest_weight_kg(user)
    if weight is None:
        return None
    goal = user.goals.filter(is_active=True, goal_type=GoalType.MUSCLE_CHANGE).first()
    per_kg = PROTEIN_MUSCLE_G_PER_KG[0] if goal and goal.importance >= 3 else PROTEIN_RDA_G_PER_KG
    return int(_q(weight * per_kg, "1"))


def update_maintenance_estimate(user: User, ended_week_start: date) -> MaintenanceEstimate | None:
    """UC5: refine the estimate from the week that just ended and save it for the new week.

    Observed maintenance = average eaten kcal per logged day - (weight change x 7,700 / 7).
    The new estimate moves 25% of the way toward that observation, by at most 150 kcal, and
    only when the week has enough data (4+ logged days and two weigh-ins 3+ days apart).
    Otherwise the old estimate is carried forward unchanged.
    """
    from apps.mealplans.services import eaten_totals_by_date  # avoid a circular import

    current = latest_maintenance(user)
    if current is None:
        return None
    new_week = ended_week_start + timedelta(days=7)
    new_kcal = current.calories_kcal

    ended_week_end = ended_week_start + timedelta(days=6)
    eaten = eaten_totals_by_date(user, ended_week_start, ended_week_end)
    logged = [day["calories_kcal"] for day in eaten.values() if day["calories_kcal"] > 0]
    weights = list(
        user.weight_entries.filter(
            recorded_at__date__gte=ended_week_start - timedelta(days=1),
            recorded_at__date__lte=ended_week_end + timedelta(days=1),
        ).order_by("recorded_at")
    )
    if len(logged) >= MIN_LOGGED_DAYS_FOR_UPDATE and len(weights) >= 2:
        first, last = weights[0], weights[-1]
        days_apart = (last.recorded_at - first.recorded_at).days
        if days_apart >= 3:
            average_intake = sum(logged) / len(logged)
            change_per_day = (last.weight_kg - first.weight_kg) / days_apart
            observed = average_intake - change_per_day * KCAL_PER_KG
            step = (observed - current.calories_kcal) * WEEKLY_ESTIMATE_WEIGHT
            step = max(-MAX_WEEKLY_ESTIMATE_CHANGE_KCAL, min(MAX_WEEKLY_ESTIMATE_CHANGE_KCAL, step))
            new_kcal = int(current.calories_kcal + step)

    estimate, _ = MaintenanceEstimate.objects.update_or_create(
        user=user, week_start=new_week, defaults={"calories_kcal": new_kcal}
    )
    refresh_recommended_targets(user)
    return estimate


# --- Goals from the survey (UC4) and UC12 ----------------------------------------------------


def goals_from_survey(user: User, survey, *, direction: str, weekly_rate_kg: Decimal | None):
    """The starting goals created by the survey. Importance 0 = the user does not care, so no
    goal is created for it. Daily calories and protein are always tracked."""
    goals = []
    importances = {
        GoalType.WEIGHT_CHANGE: survey.weight_change_importance,
        GoalType.MUSCLE_CHANGE: survey.muscle_change_importance,
        GoalType.DAILY_VITAMINS: survey.daily_vitamins_importance,
        GoalType.NEW_FOODS: survey.new_foods_importance,
        GoalType.TASTE: survey.taste_importance,
    }
    for goal_type, importance in importances.items():
        if importance == 0 and goal_type != GoalType.WEIGHT_CHANGE:
            continue
        goal = {"goal_type": goal_type, "importance": importance}
        if goal_type == GoalType.WEIGHT_CHANGE:
            goal |= {
                "horizon": Goal.Horizon.LONG_TERM,
                "direction": direction,
                "weekly_rate_kg": None if direction == Goal.Direction.MAINTAIN else weekly_rate_kg,
                "unit": "kg",
            }
        elif goal_type == GoalType.MUSCLE_CHANGE:
            goal |= {"horizon": Goal.Horizon.LONG_TERM, "unit": "g/kg protein"}
        elif goal_type == GoalType.DAILY_VITAMINS:
            goal |= {"horizon": Goal.Horizon.DAILY, "unit": "% of targets"}
        elif goal_type == GoalType.NEW_FOODS:
            goal |= {"horizon": Goal.Horizon.LONG_TERM, "unit": "foods this week"}
        else:
            goal |= {"horizon": Goal.Horizon.DAILY, "unit": "favorite foods"}
        goals.append(goal)
    goals.append(
        {"goal_type": GoalType.DAILY_CALORIES, "horizon": Goal.Horizon.DAILY, "unit": "kcal"}
    )
    goals.append({"goal_type": GoalType.DAILY_PROTEIN, "horizon": Goal.Horizon.DAILY, "unit": "g"})
    return goals


def check_weight_goal_allowed(user: User, goals: list[dict], survey=None) -> None:
    """Health rules for weight loss (common/health.py). Raises ValueError with the reason."""
    for goal in goals:
        if goal.get("goal_type") != GoalType.WEIGHT_CHANGE:
            continue
        if goal.get("direction") != Goal.Direction.LOSE:
            continue
        rate = goal.get("weekly_rate_kg")
        if rate is not None and Decimal(rate) > MAX_WEIGHT_LOSS_KG_PER_WEEK:
            raise ValueError("Weight loss is limited to 0.9 kg (2 lb) per week.")
        survey = survey or latest_survey(user)
        weight = latest_weight_kg(user) or (survey.weight_kg if survey else None)
        if survey is None or weight is None:
            continue
        reason = weight_loss_blocked_reason(
            weight_kg=weight,
            height_cm=survey.height_cm,
            pregnant_or_breastfeeding=survey.pregnant_or_breastfeeding,
        )
        if reason:
            raise ValueError(reason)


def _fill_targets(user: User, goals: list[Goal]) -> None:
    """Recommended calorie and protein targets for goals without a custom one."""
    for goal in goals:
        if goal.goal_type == GoalType.MUSCLE_CHANGE and goal.target_value is None:
            goal.target_value = PROTEIN_MUSCLE_G_PER_KG[0]
            goal.save(update_fields=["target_value"])
    refresh_recommended_targets(user)


def save_goals(user: User, goals: list[dict]) -> list[Goal]:
    """Replace the active goals: old ones become inactive (history is kept), new rows are saved
    with the current date and time."""
    now = timezone.now()
    user.goals.filter(is_active=True).update(is_active=False)
    created = [Goal.objects.create(user=user, created_at=now, **goal) for goal in goals]
    # Calorie and protein targets depend on the weight and muscle goals, so fill them after.
    _fill_targets(user, created)
    return created


def check_custom_targets(user: User, goals: list[Goal]) -> None:
    """A target the user typed must be inside the health limits (checked after the new goals
    are saved, because the weight goal decides whether a deficit is allowed). Raises ValueError
    with the reason; update_goals runs in a transaction, so nothing is kept."""
    limits = target_limits(user)
    for goal in goals:
        if goal.goal_type not in (GoalType.DAILY_CALORIES, GoalType.DAILY_PROTEIN):
            continue
        if not goal.is_custom_target:
            continue
        if goal.target_value is None:
            raise ValueError("Enter your own target, or use the recommended one.")
        is_calories = goal.goal_type == GoalType.DAILY_CALORIES
        info = limits["calorie_target" if is_calories else "protein_target"]
        unit = "kcal" if is_calories else "g of protein"
        if info["min"] is not None and goal.target_value < info["min"]:
            why = (
                "a safe calorie minimum, and no faster than 0.9 kg (2 lb) a week"
                if is_calories
                else "the adult RDA, 0.8 g per kg of body weight"
            )
            raise ValueError(
                f"The lowest daily target allowed for you is {info['min']} {unit} ({why})."
            )
        if info["max"] is not None and goal.target_value > info["max"]:
            raise ValueError(f"The highest daily target allowed is {info['max']} {unit}.")


@transaction.atomic
def update_goals(user: User, goals: list[dict]) -> list[Goal]:
    """UC12 Update Goals: mark current goals inactive, save the new ones with the current date
    and time, then recalculate(user). Future automatic plans use the new goals.

    Daily calories and protein are always tracked: if the new set leaves them out, they are
    added back; a target left empty is computed from the current estimates.
    """
    check_weight_goal_allowed(user, goals)
    types = {goal["goal_type"] for goal in goals}
    for goal_type, unit in ((GoalType.DAILY_CALORIES, "kcal"), (GoalType.DAILY_PROTEIN, "g")):
        if goal_type not in types:
            goals.append({"goal_type": goal_type, "horizon": Goal.Horizon.DAILY, "unit": unit})
    created = save_goals(user, goals)
    check_custom_targets(user, created)
    recalculate(user)
    return created


# --- Weight (UC14) --------------------------------------------------------------------------


def record_weight(user: User, weight_kg: Decimal, recorded_at: datetime | None = None):
    """UC14 Record Body Weight: save the entry, then recalculate(user).

    The protein target is based on body weight, so it is refreshed too.
    """
    with transaction.atomic():
        entry = WeightEntry.objects.create(
            user=user, weight_kg=weight_kg, recorded_at=recorded_at or timezone.now()
        )
        refresh_recommended_targets(user)
    recalculate(user)
    return entry


# --- UC13 Recalculate Progress --------------------------------------------------------------


def nutrient_targets_for(user: User, day: date) -> dict[int, Decimal]:
    """The user's daily target for each tracked vitamin and mineral (NIH ODS, by age and sex).

    The survey asks "pregnant or breastfeeding" as one question, so for those users the higher
    of the pregnancy and lactation values is used; for "prefer not to say", the higher of the
    male and female values. Either way a target is never set too low.
    """
    survey = latest_survey(user)
    if survey is None or user.date_of_birth is None:
        return {}
    age = age_on(user.date_of_birth, day)
    if survey.sex == "female" and survey.pregnant_or_breastfeeding:
        groups = {"sex": "female", "life_stage__in": ("pregnant", "lactating")}
    elif survey.sex in ("female", "male"):
        groups = {"sex": survey.sex, "life_stage": "general"}
    else:
        groups = {"life_stage": "general"}
    targets: dict[int, Decimal] = {}
    for row in NutrientTarget.objects.filter(age_min__lte=age, **groups):
        if row.age_max is None or age <= row.age_max:
            current = targets.get(row.nutrient_usda_id, Decimal(0))
            targets[row.nutrient_usda_id] = max(current, row.daily_target)
    return targets


def vitamin_breakdown(user: User, day: date) -> list[dict]:
    """UC10: each vitamin and mineral eaten on `day` against the user's target, lowest
    percentage first (so the gaps show at the top). Only checked-off foods count."""
    from apps.mealplans.services import eaten_micronutrients  # avoid a circular import

    targets = nutrient_targets_for(user, day)
    if not targets:
        return []
    eaten = eaten_micronutrients(user, day)
    names = {
        row["nutrient_usda_id"]: (row["nutrient_name"], row["unit"])
        for row in NutrientTarget.objects.filter(nutrient_usda_id__in=targets).values(
            "nutrient_usda_id", "nutrient_name", "unit"
        )
    }
    rows = []
    for nutrient, target in targets.items():
        amount = eaten.get(nutrient, Decimal(0))
        name, unit = names[nutrient]
        rows.append(
            {
                "nutrient_usda_id": nutrient,
                "name": name,
                "unit": unit,
                "eaten": _q(amount),
                "target": _q(target),
                "percent": _q(min(Decimal(100), amount * 100 / target)) if target else None,
            }
        )
    return sorted(rows, key=lambda r: (r["percent"] or 0, r["name"]))


def _nutrient_percent(user: User, eaten_nutrients: dict[int, Decimal], day: date):
    """Average % of the daily vitamin and mineral targets reached (each capped at 100%), or
    None when no targets apply to this user."""
    targets = nutrient_targets_for(user, day)
    percents = [
        min(Decimal(100), eaten_nutrients.get(nutrient, Decimal(0)) * 100 / target)
        for nutrient, target in targets.items()
        if target
    ]
    return _q(sum(percents) / len(percents)) if percents else None


def _percent(value: Decimal, target) -> Decimal | None:
    if not target:
        return None
    return _q(min(Decimal(100), Decimal(value) / Decimal(target) * 100))


def recalculate(user: User, day: date | None = None) -> None:
    """UC13 Recalculate Progress.

    Uses the nutrition of checked-off foods only (mealplans.MealItem.checked_at is set), the
    user's weight entries, active goals and the latest MaintenanceEstimate. Saves one
    GoalProgress row per active goal: update_or_create(goal=..., date=<that local day>).
    `day` defaults to the user's local today (UC9 passes the day of the item checked off).
    Fast: a fixed number of queries, whatever the history size (NFR 4 s).
    """
    from apps.mealplans import services as mealplan_services  # avoid a circular import

    day = day or local_today(user.timezone)
    goals = list(user.goals.filter(is_active=True))
    if not goals:
        return
    totals = mealplan_services.eaten_totals_by_date(user, day, day).get(day)
    totals = totals or {"calories_kcal": Decimal(0), "protein_g": Decimal(0)}
    weight = latest_weight_kg(user)

    for goal in goals:
        value, percent = Decimal(0), None
        if goal.goal_type == GoalType.DAILY_CALORIES:
            value = totals["calories_kcal"]
            percent = _percent(value, goal.target_value)
        elif goal.goal_type == GoalType.DAILY_PROTEIN:
            value = totals["protein_g"]
            percent = _percent(value, goal.target_value)
        elif goal.goal_type == GoalType.MUSCLE_CHANGE:
            value = totals["protein_g"] / weight if weight else Decimal(0)
            percent = _percent(value, goal.target_value or PROTEIN_MUSCLE_G_PER_KG[0])
        elif goal.goal_type == GoalType.WEIGHT_CHANGE:
            value = weight or Decimal(0)
            percent = _weight_goal_percent(user, goal, weight)
        elif goal.goal_type == GoalType.DAILY_VITAMINS:
            nutrients = mealplan_services.eaten_micronutrients(user, day)
            percent = _nutrient_percent(user, nutrients, day)
            value = percent or Decimal(0)
        elif goal.goal_type == GoalType.NEW_FOODS:
            start = week_start_of(day)
            value = Decimal(mealplan_services.distinct_foods_eaten(user, start, day))
        elif goal.goal_type == GoalType.TASTE:
            value = Decimal(mealplan_services.favorite_foods_eaten(user, day))
        GoalProgress.objects.update_or_create(
            goal=goal, date=day, defaults={"value": _q(value), "percent_complete": percent}
        )


def _weight_goal_percent(user: User, goal: Goal, weight: Decimal | None) -> Decimal | None:
    """How far from the starting weight (when the goal was set) to the target weight."""
    if goal.target_value is None or weight is None:
        return None
    start = (
        user.weight_entries.filter(recorded_at__lte=goal.created_at)
        .order_by("-recorded_at")
        .first()
        or user.weight_entries.order_by("recorded_at").first()
    )
    if start is None or start.weight_kg == goal.target_value:
        return None
    done = (start.weight_kg - weight) / (start.weight_kg - goal.target_value) * 100
    return _q(max(Decimal(0), min(Decimal(100), done)))


# --- UC10 and UC11 --------------------------------------------------------------------------


def goals_page(user: User) -> dict:
    """UC10 View Goals and Progress: data for GoalsPageSerializer, including one random
    GoalBenefit for one of the user's active goal types."""
    today = local_today(user.timezone)
    recalculate(user, today)
    goals = list(user.goals.filter(is_active=True))
    latest = {row.goal_id: row for row in GoalProgress.objects.filter(goal__in=goals, date=today)}

    def rows(horizon):
        return [
            {
                "goal": goal,
                "value": latest[goal.pk].value if goal.pk in latest else Decimal(0),
                "percent_complete": latest[goal.pk].percent_complete if goal.pk in latest else None,
                "date": today,
            }
            for goal in goals
            if goal.horizon == horizon
        ]

    benefits = list(GoalBenefit.objects.filter(goal_type__in={g.goal_type for g in goals}))
    estimate = latest_maintenance(user)
    return {
        "daily_goals": rows(Goal.Horizon.DAILY),
        "long_term_goals": rows(Goal.Horizon.LONG_TERM),
        "maintenance_calories_kcal": estimate.calories_kcal if estimate else None,
        "weight_history": list(user.weight_entries.order_by("-recorded_at")[:60]),
        "random_benefit": random.choice(benefits) if benefits else None,
        **target_limits(user),
        "weight_loss_blocked_reason": weight_loss_blocked(user),
        "vitamins": vitamin_breakdown(user, today),
    }


def calendar(user: User, start: date | None = None, end: date | None = None) -> dict:
    """UC11 View Progress Calendar: from account creation to today (user's local dates), each
    day complete (at least one food checked off) or incomplete.
    Uses mealplans.services.completed_days(user, start, end)."""
    from apps.mealplans.services import completed_days

    created_on = user.date_joined.astimezone(ZoneInfo(user.timezone)).date()
    today = local_today(user.timezone)
    start = max(start or created_on, created_on)
    end = min(end or today, today)
    done = completed_days(user, start, end) if start <= end else set()
    days = []
    day = start
    while day <= end:
        days.append({"date": day, "complete": day in done})
        day += timedelta(days=1)
    return {"account_created_on": created_on, "days": days}


def history(user: User, days: int = 7) -> dict:
    """UC10/UC13 over time: each of the last `days` local days (today included) with eaten
    calories, protein and the combined vitamin percentage, and for every vitamin and mineral its
    average over the days that have food logged, so gaps that repeat become visible.
    Days with nothing checked off are shown but left out of the averages, and so is today (it is
    not over yet, so a half-logged day would pull every average down)."""
    from apps.mealplans.services import eaten_micronutrients_by_date, eaten_totals_by_date

    today = local_today(user.timezone)
    start = today - timedelta(days=days - 1)
    macros = eaten_totals_by_date(user, start, today)
    micros = eaten_micronutrients_by_date(user, start, today)
    targets = nutrient_targets_for(user, today)
    names = {
        row["nutrient_usda_id"]: (row["nutrient_name"], row["unit"])
        for row in NutrientTarget.objects.filter(nutrient_usda_id__in=targets).values(
            "nutrient_usda_id", "nutrient_name", "unit"
        )
    }
    goals = {g.goal_type: g for g in user.goals.filter(is_active=True)}

    def target(goal_type):
        goal = goals.get(goal_type)
        return int(goal.target_value) if goal and goal.target_value else None

    rows, logged = [], []
    for offset in range(days):
        day = start + timedelta(days=offset)
        eaten = macros.get(day)
        vitamin_percent = (
            _nutrient_percent(user, micros.get(day, {}), day) if day in macros else None
        )
        rows.append(
            {
                "date": day,
                "logged": eaten is not None,
                "calories_kcal": eaten["calories_kcal"] if eaten else Decimal(0),
                "protein_g": eaten["protein_g"] if eaten else Decimal(0),
                "vitamins_percent": vitamin_percent,
            }
        )
        if eaten is not None and day != today:
            logged.append(day)
    vitamins = []
    for nutrient, daily_target in targets.items():
        amounts = [micros.get(day, {}).get(nutrient, Decimal(0)) for day in logged]
        average = sum(amounts) / len(amounts) if amounts else Decimal(0)
        name, unit = names[nutrient]
        vitamins.append(
            {
                "nutrient_usda_id": nutrient,
                "name": name,
                "unit": unit,
                "target": _q(daily_target),
                "average_eaten": _q(average),
                "average_percent": _q(min(Decimal(100), average * 100 / daily_target))
                if logged and daily_target
                else None,
                "days_below_half": sum(1 for a in amounts if a * 2 < daily_target),
            }
        )
    vitamins.sort(key=lambda v: (v["average_percent"] or 0, v["name"]))
    return {
        "days": rows,
        "logged_days": len(logged),
        "calorie_target": target(GoalType.DAILY_CALORIES),
        "protein_target": target(GoalType.DAILY_PROTEIN),
        "vitamins": vitamins,
    }
