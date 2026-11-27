from django.contrib import admin

from .models import (
    Goal,
    GoalBenefit,
    GoalProgress,
    MaintenanceEstimate,
    NutrientTarget,
    WeightEntry,
)


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "goal_type",
        "horizon",
        "direction",
        "weekly_rate_kg",
        "target_value",
        "importance",
        "is_active",
    ]
    list_filter = ["goal_type", "horizon", "is_active"]
    search_fields = ["user__email"]
    raw_id_fields = ["user"]


@admin.register(GoalBenefit)
class GoalBenefitAdmin(admin.ModelAdmin):
    list_display = ["goal_type", "text"]
    list_filter = ["goal_type"]


@admin.register(WeightEntry)
class WeightEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "weight_kg", "recorded_at"]
    search_fields = ["user__email"]
    raw_id_fields = ["user"]


@admin.register(GoalProgress)
class GoalProgressAdmin(admin.ModelAdmin):
    list_display = ["goal", "date", "value", "percent_complete", "updated_at"]
    list_filter = ["goal__goal_type"]
    search_fields = ["goal__user__email"]
    raw_id_fields = ["goal"]


@admin.register(MaintenanceEstimate)
class MaintenanceEstimateAdmin(admin.ModelAdmin):
    list_display = ["user", "week_start", "calories_kcal", "created_at"]
    search_fields = ["user__email"]
    raw_id_fields = ["user"]


@admin.register(NutrientTarget)
class NutrientTargetAdmin(admin.ModelAdmin):
    """Fill from the NIH ODS fact sheets; cite each page in source_url."""

    list_display = [
        "nutrient_name",
        "sex",
        "age_min",
        "age_max",
        "life_stage",
        "daily_target",
        "upper_limit",
        "unit",
    ]
    list_filter = ["sex", "life_stage", "nutrient_name"]
