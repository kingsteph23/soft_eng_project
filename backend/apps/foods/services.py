"""Business logic for foods and recipes.

Visibility rule: a user sees shared rows (USDA foods, admin recipes) plus their own private
rows. Archived rows are hidden from search and pickers but still shown where they are already
used (past plans). Use these helpers for every query so the rule holds everywhere.
"""

import re
from functools import lru_cache

from django.db import transaction
from django.db.models import Case, IntegerField, Q, QuerySet, Value, When
from django.db.models.functions import Length

from apps.accounts.models import User

from .models import Food, FoodPortion, Rating, Recipe, RecipeIngredient
from .naming import same_food_key

NUTRITION_FIELDS = (
    "calories_kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "sugar_g",
    "sodium_mg",
)


class FoodError(ValueError):
    """A request the user may not make (shown to them as a 400 error)."""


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


# --- Keyword matching (allergens, diets, avoided ingredients) ---------------------------------


@lru_cache(maxsize=256)
def _keyword_pattern(keywords: tuple[str, ...]) -> re.Pattern | None:
    """Whole words with an optional plural: "egg" matches "egg" and "eggs" but not "eggplant"."""
    words = [re.escape(k.strip().lower()) for k in keywords if k.strip()]
    if not words:
        return None
    return re.compile(r"\b(?:" + "|".join(words) + r")(?:s|es)?\b")


def text_matches_keywords(text: str, keywords) -> bool:
    """True if the text contains one of the keywords (whole words, plurals included)."""
    pattern = _keyword_pattern(tuple(keywords))
    return bool(pattern and pattern.search(text.lower()))


def matches_any_keyword(food: Food, keywords) -> bool:
    """True if the food's name or category contains one of the keywords (best effort)."""
    pattern = _keyword_pattern(tuple(keywords))
    if pattern is None:
        return False
    return bool(pattern.search(f"{food.name} {food.category}".lower()))


# --- Food database (search and details) ------------------------------------------------------


def _matching(user: User, query: str, source: str | None) -> QuerySet[Food]:
    foods = foods_visible_to(user)
    if source in (Food.Source.USDA, Food.Source.CUSTOM):
        foods = foods.filter(source=source)
    for word in query.split()[:8]:
        foods = foods.filter(name__icontains=word)
    return foods


def group_key(food: Food) -> str:
    """Foods with the same key are versions of the same food (see naming.same_food_key). A user's
    own foods are never grouped with anything."""
    if food.source == Food.Source.CUSTOM:
        return f"custom:{food.pk}"
    return same_food_key(food.name)


# Which version leads its group: the user's own, then USDA's "as eaten" version (FNDDS, which
# has household portions), then SR Legacy. The others are listed with it, never hidden.
_PREFERENCE = {"": 0, "survey_fndds_food": 1, "sr_legacy_food": 2}


def search_foods(
    user: User, query: str, limit: int = 25, source: str | None = None
) -> list[tuple[Food, list[Food]]]:
    """Food database search, used when browsing foods and when editing a plan (UC7).

    Every word of the query must appear in the name (so "chicken roasted" finds "Chicken,
    broilers or fryers, breast, meat only, cooked, roasted"). The user's own foods come first,
    then shorter names, which are usually the plainer, more general foods.
    Returns (food, other versions) pairs: versions of the same food are grouped into one result,
    each keeping its own nutrition (nothing is merged or dropped).
    Performance (4-second NFR): a bounded number of rows, only foods_visible_to(user), and never
    USDA's web API.
    """
    rows = list(
        _matching(user, query, source)
        .annotate(
            mine=Case(
                When(source=Food.Source.CUSTOM, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            ),
            name_length=Length("name"),
        )
        .order_by("mine", "name_length", "name")[: limit * 4]
    )
    groups: dict[str, list[Food]] = {}
    for food in rows:
        groups.setdefault(group_key(food), []).append(food)
    results = []
    for versions in list(groups.values())[:limit]:
        versions.sort(key=lambda f: _PREFERENCE.get(f.usda_data_type, 3))
        results.append((versions[0], versions[1:]))
    return results


def count_matches(user: User, query: str, source: str | None = None) -> int:
    """How many different foods match (versions of the same food counted once)."""
    names = _matching(user, query, source).values_list("pk", "name", "source")
    return len(
        {
            f"custom:{pk}" if src == Food.Source.CUSTOM else same_food_key(name)
            for pk, name, src in names
        }
    )


def get_visible_food(user: User, pk: int) -> Food | None:
    """One food the user may see (archived ones too: they still appear in past plans)."""
    return (
        foods_visible_to(user, include_archived=True)
        .prefetch_related("portions", "ingredients", "nutrients__nutrient")
        .filter(pk=pk)
        .first()
    )


# --- UC8 custom foods --------------------------------------------------------------------------


def _save_portions(food: Food, portions: list[dict]) -> None:
    food.portions.all().delete()
    FoodPortion.objects.bulk_create(
        FoodPortion(
            food=food,
            description=p["description"],
            gram_weight=p["gram_weight"],
            position=p.get("position", i),
        )
        for i, p in enumerate(portions)
    )


@transaction.atomic
def create_custom_food(user: User, data: dict) -> Food:
    """UC8 Save Custom Preset (ingredient): a Food with source=custom and owner=user, plus any
    portions the user defined."""
    portions = data.pop("portions", [])
    food = Food(source=Food.Source.CUSTOM, owner=user, **data)
    food.full_clean()
    food.save()
    _save_portions(food, portions)
    return food


def _custom_food_in_use(food: Food) -> bool:
    from apps.mealplans.models import MealItem  # avoid a circular import

    return (
        MealItem.objects.filter(food=food).exists()
        or RecipeIngredient.objects.filter(food=food).exists()
    )


@transaction.atomic
def update_custom_food(user: User, food: Food, data: dict) -> Food:
    """Edit one of the user's custom foods.

    Name/brand/portion changes apply in place. If the NUTRITION changes and the food is already
    used in a meal plan or recipe, create a new Food (previous_version=food), archive the old
    one, and return the new one, so days already logged keep their original numbers.
    """
    if food.source != Food.Source.CUSTOM or food.owner_id != user.pk:
        raise FoodError("You can only edit your own custom foods.")
    portions = data.pop("portions", None)
    nutrition_changed = any(
        field in data and data[field] != getattr(food, field) for field in NUTRITION_FIELDS
    )
    if nutrition_changed and _custom_food_in_use(food):
        new = Food(source=Food.Source.CUSTOM, owner=user, previous_version=food)
        for field in ("name", "brand", "category", *NUTRITION_FIELDS):
            setattr(new, field, data.get(field, getattr(food, field)))
        new.full_clean()
        new.save()
        old_portions = [
            {"description": p.description, "gram_weight": p.gram_weight, "position": p.position}
            for p in food.portions.all()
        ]
        _save_portions(new, portions if portions is not None else old_portions)
        food.is_archived = True
        food.save(update_fields=["is_archived", "updated_at"])
        return new
    for field, value in data.items():
        setattr(food, field, value)
    food.full_clean()
    food.save()
    if portions is not None:
        _save_portions(food, portions)
    return food


def archive_custom_food(user: User, food: Food) -> Food:
    """Hide one of the user's custom foods (instead of deleting it: past plans still use it)."""
    if food.source != Food.Source.CUSTOM or food.owner_id != user.pk:
        raise FoodError("You can only remove your own custom foods.")
    food.is_archived = True
    food.save(update_fields=["is_archived", "updated_at"])
    return food


# --- UC8 recipes ------------------------------------------------------------------------------


def recipe_nutrition(recipe: Recipe) -> dict:
    """Totals for the whole recipe and per serving, computed from its ingredients."""
    totals = dict.fromkeys(("calories_kcal", "protein_g", "carbs_g", "fat_g"), 0.0)
    for line in recipe.ingredients.all():
        for field in totals:
            value = getattr(line.food, field)
            if value is not None:
                totals[field] += float(value) * float(line.quantity_g) / 100
    servings = max(recipe.servings, 1)
    return {
        "total": {k: round(v, 1) for k, v in totals.items()},
        "per_serving": {k: round(v / servings, 1) for k, v in totals.items()},
    }


@transaction.atomic
def save_recipe(user: User, data: dict, recipe: Recipe | None = None) -> Recipe:
    """UC8 Save Custom Preset (meal): create or update one of the user's own recipes and its
    ingredients. Only foods from foods_visible_to(user) may be used. Users can never edit a
    shared recipe (is_shared); only administrators can, in the admin panel. Shared recipes
    should use USDA foods only."""
    if recipe is not None and (recipe.is_shared or recipe.owner_id != user.pk):
        raise FoodError("You can only edit your own recipes.")
    ingredients = data.pop("ingredients", [])
    if not ingredients:
        raise FoodError("A recipe needs at least one ingredient.")
    visible_ids = set(
        foods_visible_to(user, include_archived=True)
        .filter(pk__in=[line["food"].pk for line in ingredients])
        .values_list("pk", flat=True)
    )
    for line in ingredients:
        if line["food"].pk not in visible_ids:
            raise FoodError(f"Unknown food: {line['food'].pk}.")

    if recipe is None:
        recipe = Recipe(owner=user, is_shared=False)
    for field, value in data.items():
        setattr(recipe, field, value)
    recipe.full_clean()
    recipe.save()
    recipe.ingredients.all().delete()
    RecipeIngredient.objects.bulk_create(
        RecipeIngredient(
            recipe=recipe,
            food=line["food"],
            quantity_g=line["quantity_g"],
            # A portion only makes sense for its own food.
            portion=line.get("portion")
            if line.get("portion") and line["portion"].food_id == line["food"].pk
            else None,
            position=line.get("position", i),
        )
        for i, line in enumerate(ingredients)
    )
    return recipe


def archive_recipe(user: User, recipe: Recipe) -> Recipe:
    """Hide one of the user's own recipes."""
    if recipe.is_shared or recipe.owner_id != user.pk:
        raise FoodError("You can only remove your own recipes.")
    recipe.is_archived = True
    recipe.save(update_fields=["is_archived", "updated_at"])
    return recipe


# --- Ratings ----------------------------------------------------------------------------------


def rate(user: User, stars: int | None, food_id: int | None = None, recipe_id: int | None = None):
    """Give a food or recipe 1-5 stars (None or 0 removes the rating). Only things the user can
    see may be rated."""
    if (food_id is None) == (recipe_id is None):
        raise FoodError("Rate either a food or a recipe.")
    if food_id is not None:
        target = {"food": foods_visible_to(user, include_archived=True).filter(pk=food_id).first()}
    else:
        target = {
            "recipe": recipes_visible_to(user, include_archived=True).filter(pk=recipe_id).first()
        }
    if next(iter(target.values())) is None:
        raise FoodError("Not found.")
    if not stars:
        Rating.objects.filter(user=user, **target).delete()
        return None
    rating, _ = Rating.objects.update_or_create(user=user, **target, defaults={"stars": stars})
    return rating
