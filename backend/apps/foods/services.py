"""Business logic for foods and presets."""

from django.db.models import Q, QuerySet

from apps.accounts.models import User

from .models import Food, MealPreset


def foods_visible_to(user: User) -> QuerySet[Food]:
    """Every USDA food plus the user's own custom ingredients. Use this for ALL food queries."""
    return Food.objects.filter(Q(source=Food.Source.USDA) | Q(owner=user))


def search_foods(user: User, query: str, limit: int = 25) -> QuerySet[Food]:
    """Food database search, used when browsing foods and when editing a plan (UC7).

    Performance (4-second NFR): the USDA import holds roughly 8,000 foods, so a name search
    is milliseconds. Keep the `limit`, and never call USDA's web API from a request.
    """
    raise NotImplementedError("Food database search")


def create_custom_ingredient(user: User, data: dict) -> Food:
    """UC8 Save Custom Preset (ingredient): a Food with source=custom and owner=user."""
    raise NotImplementedError("UC8 Save Custom Preset (ingredient)")


def save_meal_preset(user: User, data: dict) -> MealPreset:
    """UC8 Save Custom Preset (meal): a MealPreset with its MealPresetItems.

    Only foods from foods_visible_to(user) may be used.
    """
    raise NotImplementedError("UC8 Save Custom Preset (meal)")
