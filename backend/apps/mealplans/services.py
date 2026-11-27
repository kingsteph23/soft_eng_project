"""Business logic for meal plans. Controllers (views.py) and the weekly scheduler call these."""

from datetime import date
from decimal import Decimal

from apps.accounts.models import User

from .models import MealItem, MealPlan


def get_or_create_week_plan(user: User, week_start: date) -> MealPlan:
    """The user's plan for the week starting on `week_start` (a Monday), created empty if missing.

    Implemented: the weekly scheduler (UC5) uses it to start manual-mode weeks blank.
    """
    if week_start.weekday() != 0:
        raise ValueError(f"week_start must be a Monday, got {week_start} ({week_start:%A}).")
    plan, _ = MealPlan.objects.get_or_create(user=user, week_start=week_start, is_preset=False)
    return plan


def generate_week(user: User, week_start: date) -> MealPlan:
    """Automatic mode (UC4 for week 1, UC5 for every later week): fill the week with meals.

    Inputs: the latest SurveyResponse (meal structure, calorie/macro ranges, allergies,
    restrictions, avoided ingredients, favourite and available foods), the user's active Goals
    and their importance, and the current MaintenanceEstimate.

    NFR: must finish well within 4 seconds, because UC4 runs it during a user's request.
    Use a bounded algorithm (e.g. greedy selection from a pre-filtered candidate list),
    never an open-ended search, and never call an external API.
    """
    raise NotImplementedError("Automatic meal plan generation")


def daily_totals(plan: MealPlan) -> list[dict]:
    """Planned and eaten nutrition totals for each day of the plan (UC6, UC7).

    Returns one dict per day 0-6: {"day_of_week", "planned": {...}, "eaten": {...}}, each
    with calories_kcal, protein_g, carbs_g, fat_g. Food values are per 100 g, so an item
    contributes value * quantity_g / 100. "eaten" counts only checked items.
    """
    raise NotImplementedError("UC6/UC7 nutrition totals")


def update_plan(user: User, plan: MealPlan, data: dict) -> MealPlan:
    """UC7 Edit Meal Plan: replace the plan's meals and items (add/remove foods, reorder meals).

    Only foods from foods.services.foods_visible_to(user) may be used.
    """
    raise NotImplementedError("UC7 Edit Meal Plan")


def apply_weekly_preset(user: User, plan: MealPlan, preset: MealPlan) -> MealPlan:
    """UC7: copy a saved weekly preset's meals into this week."""
    raise NotImplementedError("UC7 Edit Meal Plan (insert weekly preset)")


def insert_recipe(user: User, meal_id: int, recipe_id: int, servings: Decimal) -> MealPlan:
    """UC7: COPY a recipe's ingredients into one meal slot, scaled to `servings`
    (quantity_g x servings / recipe.servings), with from_recipe set on each new item.
    Only recipes from foods.services.recipes_visible_to(user)."""
    raise NotImplementedError("UC7 Edit Meal Plan (insert recipe)")


def save_weekly_preset(user: User, plan: MealPlan, name: str) -> MealPlan:
    """UC7/UC8: save a copy of a week as a named weekly preset."""
    raise NotImplementedError("Save weekly preset")


def set_item_checked(user: User, item: MealItem, checked: bool) -> MealItem:
    """UC9 Log Eaten Food: set item.checked_at to now (checked) or None (unchecked), then call
    progress.services.recalculate(user) (UC13)."""
    raise NotImplementedError("UC9 Log Eaten Food")


def completed_days(user: User, start: date, end: date) -> set[date]:
    """UC11: the user's local dates between start and end (inclusive) with at least one checked
    item. A plan's day N is the date week_start + N days."""
    raise NotImplementedError("UC11 day completion")
