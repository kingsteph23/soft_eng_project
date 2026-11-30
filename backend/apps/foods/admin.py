from django.contrib import admin

from .models import (
    Allergen,
    DietaryRestriction,
    Food,
    FoodIngredient,
    FoodNutrient,
    FoodPortion,
    Nutrient,
    Recipe,
    RecipeIngredient,
)


class FoodPortionInline(admin.TabularInline):
    model = FoodPortion
    extra = 0


class FoodIngredientInline(admin.TabularInline):
    model = FoodIngredient
    fk_name = "food"
    extra = 0
    raw_id_fields = ["ingredient"]


class FoodNutrientInline(admin.TabularInline):
    model = FoodNutrient
    extra = 0
    autocomplete_fields = ["nutrient"]


@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "brand",
        "source",
        "category",
        "calories_kcal",
        "protein_g",
        "is_archived",
        "exclude_from_plans",
    ]
    list_editable = ["exclude_from_plans"]
    list_filter = ["source", "usda_data_type", "is_archived", "exclude_from_plans", "category"]
    search_fields = ["name", "brand", "fdc_id", "usda_code"]
    raw_id_fields = ["owner", "previous_version"]
    inlines = [FoodPortionInline, FoodIngredientInline, FoodNutrientInline]


@admin.register(Nutrient)
class NutrientAdmin(admin.ModelAdmin):
    list_display = ["usda_id", "name", "unit_name"]
    search_fields = ["name", "usda_id"]


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 0
    raw_id_fields = ["food", "portion"]


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    """Shared recipes (is_shared, no owner) are the Recipe Database; create those here."""

    list_display = ["name", "is_shared", "owner", "servings", "prep_time_minutes", "is_archived"]
    list_filter = ["is_shared", "is_archived"]
    search_fields = ["name", "owner__email"]
    raw_id_fields = ["owner"]
    inlines = [RecipeIngredientInline]


@admin.register(Allergen)
class AllergenAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "match_keywords"]


@admin.register(DietaryRestriction)
class DietaryRestrictionAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "excluded_keywords"]
