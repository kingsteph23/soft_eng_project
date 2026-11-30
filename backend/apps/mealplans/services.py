"""Business logic for meal plans. Controllers (views.py) and the weekly scheduler call these."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from apps.accounts.models import User
from apps.foods.models import FoodNutrient
from apps.foods.services import foods_visible_to, recipes_visible_to
from common.weeks import local_today

from .models import Meal, MealItem, MealPlan

MACROS = ("calories_kcal", "protein_g", "carbs_g", "fat_g")


class PlanError(ValueError):
    """A request the user may not make (shown to them as a 400 error)."""


def _q(value) -> Decimal:
    return Decimal(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def plan_queryset():
    """Plans with everything the week view needs, in a fixed number of queries."""
    items = (
        MealItem.objects.select_related("food")
        .prefetch_related("food__portions")
        .order_by("position", "id")
    )
    return MealPlan.objects.prefetch_related(
        Prefetch("meals", queryset=Meal.objects.prefetch_related(Prefetch("items", items)))
    )


def reload(plan: MealPlan) -> MealPlan:
    return plan_queryset().get(pk=plan.pk)


def get_or_create_week_plan(user: User, week_start: date) -> MealPlan:
    """The user's plan for the week starting on `week_start` (a Monday), created empty if missing.

    The weekly scheduler (UC5) uses it to start manual-mode weeks blank.
    """
    if week_start.weekday() != 0:
        raise ValueError(f"week_start must be a Monday, got {week_start} ({week_start:%A}).")
    plan, _ = MealPlan.objects.get_or_create(user=user, week_start=week_start, is_preset=False)
    return plan


def _days_with_checked_items(plan: MealPlan) -> set[int]:
    return set(
        MealItem.objects.filter(meal__plan=plan, checked_at__isnull=False).values_list(
            "meal__day_of_week", flat=True
        )
    )


@transaction.atomic
def generate_week(user: User, week_start: date) -> MealPlan:
    """Automatic mode (UC4 for week 1, UC5 for every later week): fill the week with meals.

    Inputs: the latest SurveyResponse (meal structure, calorie/macro ranges, allergies,
    restrictions, avoided ingredients, favourite and available foods), the user's active Goals
    and their importance, and the current MaintenanceEstimate. The algorithm is described in
    generator.py. Days where the user already checked off food are kept as they are.

    NFR: bounded (one query for candidate foods, a fixed number of picks), well within 4 s.
    """
    from apps.progress import services as progress  # avoid a circular import
    from apps.progress.models import GoalType

    from .generator import generate

    plan = get_or_create_week_plan(user, week_start)
    survey = progress.latest_survey(user)
    daily_kcal = progress.active_calorie_target(user)  # the user's own target, if set
    if daily_kcal is None:
        return plan  # no calorie estimate yet (survey not taken): leave the week blank
    muscle = user.goals.filter(is_active=True, goal_type=GoalType.MUSCLE_CHANGE).first()
    protein_focus = bool(muscle and muscle.importance >= 3)

    keep_days = _days_with_checked_items(plan)
    plan.meals.exclude(day_of_week__in=keep_days).delete()
    items = []
    for day, position, slot, picks in generate(user, week_start, survey, daily_kcal, protein_focus):
        if day in keep_days:
            continue
        # One insert per meal (MySQL does not return ids from a bulk insert), one for all items.
        meal = Meal.objects.create(
            plan=plan, day_of_week=day, position=position, meal_type=slot.meal_type, name=slot.name
        )
        items += [
            MealItem(
                meal=meal,
                food=pick.food,
                quantity_g=pick.grams,
                portion_id=pick.portion_id,
                from_recipe=pick.recipe,
                position=i,
            )
            for i, pick in enumerate(picks)
        ]
    MealItem.objects.bulk_create(items)
    plan.save(update_fields=["updated_at"])
    return plan


def _totals(items) -> dict:
    totals = dict.fromkeys(MACROS, Decimal(0))
    for item in items:
        for field in MACROS:
            value = getattr(item.food, field)
            if value is not None:
                totals[field] += value * item.quantity_g / 100
    return {k: _q(v) for k, v in totals.items()}


def daily_totals(plan: MealPlan) -> list[dict]:
    """Planned and eaten nutrition totals for each day of the plan (UC6, UC7).

    Returns one dict per day 0-6: {"day_of_week", "planned": {...}, "eaten": {...}}, each
    with calories_kcal, protein_g, carbs_g, fat_g. Food values are per 100 g, so an item
    contributes value * quantity_g / 100. "eaten" counts only checked items.
    Uses the plan's prefetched meals and items (see plan_queryset), so no extra queries.
    """
    by_day = defaultdict(list)
    for meal in plan.meals.all():
        by_day[meal.day_of_week].extend(meal.items.all())
    return [
        {
            "day_of_week": day,
            "planned": _totals(by_day[day]),
            "eaten": _totals([item for item in by_day[day] if item.checked_at is not None]),
        }
        for day in range(7)
    ]


def _validated_items(user: User, meals: list[dict]) -> None:
    """Only foods the user may see, and portions that belong to their food."""
    food_ids = {item["food"].pk for meal in meals for item in meal.get("items", [])}
    visible = set(
        foods_visible_to(user, include_archived=True)
        .filter(pk__in=food_ids)
        .values_list("pk", flat=True)
    )
    for meal in meals:
        for item in meal.get("items", []):
            if item["food"].pk not in visible:
                raise PlanError(f"Unknown food: {item['food'].pk}.")
            portion = item.get("portion")
            if portion is not None and portion.food_id != item["food"].pk:
                item["portion"] = None


def _write_meals(plan: MealPlan, meals: list[dict], checked: dict[int, object]) -> None:
    for meal_position, meal_data in enumerate(meals):
        meal = Meal.objects.create(
            plan=plan,
            day_of_week=meal_data["day_of_week"],
            position=meal_data.get("position", meal_position),
            meal_type=meal_data.get("meal_type", Meal.MealType.OTHER),
            name=meal_data["name"],
        )
        MealItem.objects.bulk_create(
            MealItem(
                meal=meal,
                food=item["food"],
                quantity_g=item["quantity_g"],
                portion=item.get("portion"),
                from_recipe_id=item.get("from_recipe_id"),
                position=item.get("position", i),
                checked_at=checked.get(item.get("id")),
            )
            for i, item in enumerate(meal_data.get("items", []))
        )


@transaction.atomic
def update_plan(user: User, plan: MealPlan, data: dict) -> MealPlan:
    """UC7 Edit Meal Plan: replace the plan's meals and items (add/remove foods, reorder meals).

    Items sent back with their `id` keep their checked-off state (UC9), so editing a plan never
    loses what the user already logged. Only foods from foods_visible_to(user) may be used.
    """
    if plan.user_id != user.pk:
        raise PlanError("Not your plan.")
    meals = data.get("meals", [])
    _validated_items(user, meals)
    checked = dict(
        MealItem.objects.filter(meal__plan=plan, checked_at__isnull=False).values_list(
            "pk", "checked_at"
        )
    )
    recipe_ids = {
        item.get("from_recipe_id") for meal in meals for item in meal.get("items", [])
    } - {None}
    allowed_recipes = set(
        recipes_visible_to(user, include_archived=True)
        .filter(pk__in=recipe_ids)
        .values_list("pk", flat=True)
    )
    for meal in meals:
        for item in meal.get("items", []):
            if item.get("from_recipe_id") not in allowed_recipes:
                item["from_recipe_id"] = None
    if plan.is_preset and "name" in data and data["name"]:
        plan.name = data["name"]
    plan.meals.all().delete()
    _write_meals(plan, meals, checked)
    plan.save()
    return plan


def _copy_meals(source: MealPlan, target: MealPlan, *, skip_days: set[int] = frozenset()):
    for meal in source.meals.prefetch_related("items"):
        if meal.day_of_week in skip_days:
            continue
        new_meal = Meal.objects.create(
            plan=target,
            day_of_week=meal.day_of_week,
            position=meal.position,
            meal_type=meal.meal_type,
            name=meal.name,
        )
        MealItem.objects.bulk_create(
            MealItem(
                meal=new_meal,
                food_id=item.food_id,
                quantity_g=item.quantity_g,
                portion_id=item.portion_id,
                from_recipe_id=item.from_recipe_id,
                position=item.position,
            )
            for item in meal.items.all()
        )


@transaction.atomic
def apply_weekly_preset(user: User, plan: MealPlan, preset: MealPlan) -> MealPlan:
    """UC7: copy a saved weekly preset's meals into this week.

    Days where the user already checked off food are kept; every other day is replaced.
    """
    if plan.user_id != user.pk or preset.user_id != user.pk or not preset.is_preset:
        raise PlanError("Not your plan or preset.")
    if plan.is_preset:
        raise PlanError("Presets can only be applied to a week.")
    keep_days = _days_with_checked_items(plan)
    plan.meals.exclude(day_of_week__in=keep_days).delete()
    _copy_meals(preset, plan, skip_days=keep_days)
    plan.save()
    return plan


@transaction.atomic
def insert_recipe(user: User, meal_id: int, recipe_id: int, servings: Decimal) -> MealPlan:
    """UC7: COPY a recipe's ingredients into one meal slot, scaled to `servings`
    (quantity_g x servings / recipe.servings), with from_recipe set on each new item.
    Only recipes from foods.services.recipes_visible_to(user)."""
    meal = Meal.objects.select_related("plan").filter(pk=meal_id, plan__user=user).first()
    if meal is None:
        raise PlanError("Meal not found.")
    recipe = recipes_visible_to(user).prefetch_related("ingredients").filter(pk=recipe_id).first()
    if recipe is None:
        raise PlanError("Recipe not found.")
    if servings <= 0:
        raise PlanError("Servings must be more than 0.")
    start = meal.items.count()
    MealItem.objects.bulk_create(
        MealItem(
            meal=meal,
            food_id=line.food_id,
            quantity_g=_q(line.quantity_g * servings / recipe.servings),
            portion_id=line.portion_id,
            from_recipe=recipe,
            position=start + i,
        )
        for i, line in enumerate(recipe.ingredients.all())
    )
    meal.plan.save(update_fields=["updated_at"])
    return meal.plan


@transaction.atomic
def save_weekly_preset(user: User, plan: MealPlan, name: str) -> MealPlan:
    """UC7/UC8: save a copy of a week as a named weekly preset."""
    if plan.user_id != user.pk:
        raise PlanError("Not your plan.")
    preset = MealPlan.objects.create(user=user, is_preset=True, name=name.strip() or "My week")
    _copy_meals(plan, preset)
    return preset


def item_date(item: MealItem) -> date | None:
    week_start = item.meal.plan.week_start
    return week_start + timedelta(days=item.meal.day_of_week) if week_start else None


def set_item_checked(user: User, item: MealItem, checked: bool) -> MealItem:
    """UC9 Log Eaten Food: set item.checked_at to now (checked) or None (unchecked), then call
    progress.services.recalculate(user) (UC13) for that day.

    Only foods in a real week (not a preset), and not on a future day: you cannot have eaten
    food planned for tomorrow yet.
    """
    from apps.progress.services import recalculate  # avoid a circular import

    if item.meal.plan.user_id != user.pk or item.meal.plan.is_preset:
        raise PlanError("Not your meal plan.")
    day = item_date(item)
    if checked and day > local_today(user.timezone):
        raise PlanError("You can only log food for today or earlier days.")
    item.checked_at = timezone.now() if checked else None
    item.save(update_fields=["checked_at"])
    recalculate(user, day)
    return item


# --- Queries used by progress (UC5, UC11, UC13) -----------------------------------------------


def _checked_items(user: User, start: date, end: date):
    """Checked items whose day falls between start and end (inclusive), with their date."""
    items = MealItem.objects.filter(
        checked_at__isnull=False,
        meal__plan__user=user,
        meal__plan__is_preset=False,
        meal__plan__week_start__gte=start - timedelta(days=6),
        meal__plan__week_start__lte=end,
    ).select_related("food", "meal__plan")
    for item in items:
        day = item_date(item)
        if start <= day <= end:
            yield day, item


def eaten_totals_by_date(user: User, start: date, end: date) -> dict[date, dict]:
    """Eaten (checked-off) calories, protein, carbs and fat per local date."""
    by_day: dict[date, list] = defaultdict(list)
    for day, item in _checked_items(user, start, end):
        by_day[day].append(item)
    return {day: _totals(items) for day, items in by_day.items()}


def eaten_micronutrients(user: User, day: date) -> dict[int, Decimal]:
    """Eaten amount of each tracked vitamin/mineral on one day, by USDA nutrient id."""
    grams_by_food: dict[int, Decimal] = defaultdict(Decimal)
    for _, item in _checked_items(user, day, day):
        grams_by_food[item.food_id] += item.quantity_g
    totals: dict[int, Decimal] = defaultdict(Decimal)
    for row in FoodNutrient.objects.filter(food_id__in=grams_by_food).values(
        "food_id", "nutrient__usda_id", "amount"
    ):
        totals[row["nutrient__usda_id"]] += row["amount"] * grams_by_food[row["food_id"]] / 100
    return dict(totals)


def eaten_micronutrients_by_date(user: User, start: date, end: date) -> dict[date, dict]:
    """Eaten vitamins and minerals per local date, by USDA nutrient id (two queries)."""
    grams: dict[date, dict[int, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for day, item in _checked_items(user, start, end):
        grams[day][item.food_id] += item.quantity_g
    food_ids = {food for foods in grams.values() for food in foods}
    per_food: dict[int, list[tuple[int, Decimal]]] = defaultdict(list)
    for row in FoodNutrient.objects.filter(food_id__in=food_ids).values(
        "food_id", "nutrient__usda_id", "amount"
    ):
        per_food[row["food_id"]].append((row["nutrient__usda_id"], row["amount"]))
    result: dict[date, dict] = {}
    for day, foods in grams.items():
        totals: dict[int, Decimal] = defaultdict(Decimal)
        for food_id, amount_g in foods.items():
            for nutrient, per_100 in per_food[food_id]:
                totals[nutrient] += per_100 * amount_g / 100
        result[day] = dict(totals)
    return result


def distinct_foods_eaten(user: User, start: date, end: date) -> int:
    return len({item.food_id for _, item in _checked_items(user, start, end)})


def favorite_foods_eaten(user: User, day: date) -> int:
    from apps.progress.services import latest_survey  # avoid a circular import

    survey = latest_survey(user)
    if survey is None:
        return 0
    favorites = set(survey.favorite_foods.values_list("pk", flat=True))
    return len({item.food_id for _, item in _checked_items(user, day, day)} & favorites)


def completed_days(user: User, start: date, end: date) -> set[date]:
    """UC11: the user's local dates between start and end (inclusive) with at least one checked
    item. A plan's day N is the date week_start + N days."""
    return {day for day, _ in _checked_items(user, start, end)}
