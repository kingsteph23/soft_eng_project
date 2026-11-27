from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.foods.models import Food
from apps.foods.serializers import FoodSerializer

from . import services
from .models import Meal, MealItem, MealPlan


class NutritionTotalsSerializer(serializers.Serializer):
    calories_kcal = serializers.DecimalField(max_digits=9, decimal_places=1)
    protein_g = serializers.DecimalField(max_digits=9, decimal_places=1)
    carbs_g = serializers.DecimalField(max_digits=9, decimal_places=1)
    fat_g = serializers.DecimalField(max_digits=9, decimal_places=1)


class DayTotalsSerializer(serializers.Serializer):
    day_of_week = serializers.IntegerField(help_text="0 = Monday ... 6 = Sunday")
    planned = NutritionTotalsSerializer(help_text="All foods in the day's plan.")
    eaten = NutritionTotalsSerializer(help_text="Only checked-off foods (UC9).")


class MealItemSerializer(serializers.ModelSerializer):
    food = FoodSerializer(read_only=True)
    food_id = serializers.PrimaryKeyRelatedField(
        source="food", queryset=Food.objects.all(), write_only=True
    )

    class Meta:
        model = MealItem
        fields = ["id", "food", "food_id", "quantity_g", "position", "checked", "checked_at"]
        read_only_fields = ["id", "checked", "checked_at"]


class MealSerializer(serializers.ModelSerializer):
    items = MealItemSerializer(many=True)

    class Meta:
        model = Meal
        fields = ["id", "day_of_week", "position", "name", "items"]
        read_only_fields = ["id"]


class MealPlanSerializer(serializers.ModelSerializer):
    """UC6 response and UC7 request: the whole week, with planned and eaten totals per day."""

    meals = MealSerializer(many=True)
    daily_totals = serializers.SerializerMethodField()

    class Meta:
        model = MealPlan
        fields = ["id", "week_start", "is_preset", "name", "meals", "daily_totals", "updated_at"]
        read_only_fields = ["id", "week_start", "is_preset", "updated_at"]

    @extend_schema_field(DayTotalsSerializer(many=True))
    def get_daily_totals(self, plan: MealPlan):
        return services.daily_totals(plan)


class ApplyWeeklyPresetSerializer(serializers.Serializer):
    weekly_preset_id = serializers.IntegerField()


class InsertMealPresetSerializer(serializers.Serializer):
    meal_preset_id = serializers.IntegerField()


class SaveWeeklyPresetSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(help_text="The week to save as a preset.")
    name = serializers.CharField(max_length=100)


class CheckItemSerializer(serializers.Serializer):
    """UC9: check (ate it) or uncheck (correct a mistake) one food."""

    checked = serializers.BooleanField()
