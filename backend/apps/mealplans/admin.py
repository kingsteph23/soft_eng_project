from django.contrib import admin

from .models import Meal, MealItem, MealPlan


class MealInline(admin.TabularInline):
    model = Meal
    extra = 0
    show_change_link = True


@admin.register(MealPlan)
class MealPlanAdmin(admin.ModelAdmin):
    list_display = ["user", "week_start", "is_preset", "name", "updated_at"]
    list_filter = ["is_preset"]
    search_fields = ["user__email", "name"]
    raw_id_fields = ["user"]
    inlines = [MealInline]


class MealItemInline(admin.TabularInline):
    model = MealItem
    extra = 0
    raw_id_fields = ["food", "portion", "from_recipe"]


@admin.register(Meal)
class MealAdmin(admin.ModelAdmin):
    list_display = ["plan", "day_of_week", "position", "meal_type", "name"]
    raw_id_fields = ["plan"]
    inlines = [MealItemInline]
