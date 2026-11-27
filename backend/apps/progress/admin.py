from django.contrib import admin

from .models import Goal, GoalBenefit, MaintenanceEstimate, ProgressSnapshot, WeightEntry


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "goal_type",
        "horizon",
        "target_value",
        "unit",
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


@admin.register(ProgressSnapshot)
class ProgressSnapshotAdmin(admin.ModelAdmin):
    list_display = ["user", "goal", "value", "percent_complete", "computed_at"]
    raw_id_fields = ["user", "goal"]


@admin.register(MaintenanceEstimate)
class MaintenanceEstimateAdmin(admin.ModelAdmin):
    list_display = ["user", "week_start", "calories_kcal", "created_at"]
    search_fields = ["user__email"]
    raw_id_fields = ["user"]
