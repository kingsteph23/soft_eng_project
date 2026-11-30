from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.foods.models import Food, FoodPortion
from apps.foods.serializers import FoodPortionSerializer, FoodSerializer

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
    # Writable on UC7 edits: an item sent back with its id keeps its checked-off state.
    id = serializers.IntegerField(required=False)
    food = FoodSerializer(read_only=True)
    # The food's household measures, so amounts can be shown as "1 cup" instead of grams.
    food_portions = FoodPortionSerializer(source="food.portions", many=True, read_only=True)
    food_id = serializers.PrimaryKeyRelatedField(
        source="food", queryset=Food.objects.all(), write_only=True
    )
    portion_id = serializers.PrimaryKeyRelatedField(
        source="portion", queryset=FoodPortion.objects.all(), allow_null=True, required=False
    )
    from_recipe_id = serializers.IntegerField(required=False, allow_null=True)
    checked = serializers.BooleanField(read_only=True, help_text="True when checked_at is set.")

    class Meta:
        model = MealItem
        fields = [
            "id",
            "food",
            "food_id",
            "food_portions",
            "quantity_g",
            "portion_id",
            "from_recipe_id",
            "position",
            "checked",
            "checked_at",
        ]
        read_only_fields = ["checked", "checked_at"]


class MealSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    items = MealItemSerializer(many=True)

    class Meta:
        model = Meal
        fields = ["id", "day_of_week", "position", "meal_type", "name", "items"]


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
        return DayTotalsSerializer(services.daily_totals(plan), many=True).data


class ApplyWeeklyPresetSerializer(serializers.Serializer):
    weekly_preset_id = serializers.IntegerField()


class InsertRecipeSerializer(serializers.Serializer):
    recipe_id = serializers.IntegerField()
    servings = serializers.DecimalField(
        max_digits=5, decimal_places=2, default=1, help_text="How many servings to insert."
    )


class SaveWeeklyPresetSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(help_text="The week to save as a preset.")
    name = serializers.CharField(max_length=100)


class CheckItemSerializer(serializers.Serializer):
    """UC9: check (ate it) or uncheck (correct a mistake) one food."""

    checked = serializers.BooleanField()
