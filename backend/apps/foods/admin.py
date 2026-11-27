from django.contrib import admin

from .models import Food, FoodNutrient, MealPreset, MealPresetItem, Nutrient


class FoodNutrientInline(admin.TabularInline):
    model = FoodNutrient
    extra = 0
    autocomplete_fields = ["nutrient"]


@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = ["name", "source", "category", "calories_kcal", "protein_g", "carbs_g", "fat_g"]
    list_filter = ["source", "usda_data_type"]
    search_fields = ["name", "fdc_id"]
    raw_id_fields = ["owner"]
    inlines = [FoodNutrientInline]


@admin.register(Nutrient)
class NutrientAdmin(admin.ModelAdmin):
    list_display = ["usda_id", "name", "unit_name"]
    search_fields = ["name", "usda_id"]


class MealPresetItemInline(admin.TabularInline):
    model = MealPresetItem
    extra = 0
    raw_id_fields = ["food"]


@admin.register(MealPreset)
class MealPresetAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "created_at"]
    search_fields = ["name", "owner__email"]
    raw_id_fields = ["owner"]
    inlines = [MealPresetItemInline]
