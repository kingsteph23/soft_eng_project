"""Business logic for foods and recipes.

Visibility rule: a user sees shared rows (USDA foods, admin recipes) plus their own private
rows. Archived rows are hidden from search and pickers but still shown where they are already
used (past plans). Use these helpers for every query so the rule holds everywhere.
"""

from django.db.models import Q, QuerySet

from apps.accounts.models import User

from .models import Food, Recipe


def foods_visible_to(user: User, *, include_archived: bool = False) -> QuerySet[Food]:
    """Every USDA food plus the user's own custom foods.

    Shared-ness comes from `source`, never from "owner is empty", so a custom food can never
    become visible to other users, even if its owner were somehow missing.
    """
    foods = Food.objects.filter(
        Q(source=Food.Source.USDA) | Q(source=Food.Source.CUSTOM, owner=user)
    )
    return foods if include_archived else foods.filter(is_archived=False)


def recipes_visible_to(user: User, *, include_archived: bool = False) -> QuerySet[Recipe]:
    """Shared recipes (Recipe Database) plus the user's own recipes."""
    recipes = Recipe.objects.filter(Q(is_shared=True) | Q(is_shared=False, owner=user))
    return recipes if include_archived else recipes.filter(is_archived=False)


def search_foods(user: User, query: str, limit: int = 25) -> QuerySet[Food]:
    """Food database search, used when browsing foods and when editing a plan (UC7).

    Performance (4-second NFR): keep the `limit`, search only foods_visible_to(user), and never
    call USDA's web API from a request.
    """
    raise NotImplementedError("Food database search")


def create_custom_food(user: User, data: dict) -> Food:
    """UC8 Save Custom Preset (ingredient): a Food with source=custom and owner=user, plus any
    portions the user defined."""
    raise NotImplementedError("UC8 Save Custom Preset (ingredient)")


def update_custom_food(user: User, food: Food, data: dict) -> Food:
    """Edit one of the user's custom foods.

    Name/brand/portion changes apply in place. If the NUTRITION changes and the food is already
    used in a meal plan or recipe, create a new Food (previous_version=food), archive the old
    one, and return the new one, so days already logged keep their original numbers.
    """
    raise NotImplementedError("Edit custom food")


def archive_custom_food(user: User, food: Food) -> Food:
    """Hide one of the user's custom foods (instead of deleting it: past plans still use it)."""
    raise NotImplementedError("Archive custom food")


def save_recipe(user: User, data: dict, recipe: Recipe | None = None) -> Recipe:
    """UC8 Save Custom Preset (meal): create or update one of the user's own recipes and its
    ingredients. Only foods from foods_visible_to(user) may be used. Users can never edit a
    shared recipe (is_shared); only administrators can, in the admin panel. Shared recipes
    should use USDA foods only."""
    raise NotImplementedError("UC8 Save Custom Preset (meal)")


def archive_recipe(user: User, recipe: Recipe) -> Recipe:
    """Hide one of the user's own recipes."""
    raise NotImplementedError("Archive recipe")
