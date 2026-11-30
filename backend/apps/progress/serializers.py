from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from .models import Goal, GoalBenefit, WeightEntry


class GoalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Goal
        fields = [
            "id",
            "goal_type",
            "horizon",
            "direction",
            "weekly_rate_kg",
            "target_value",
            "is_custom_target",
            "unit",
            "importance",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        # Same health rules as Goal.clean() (weight-loss rate cap, weight-only fields).
        try:
            Goal(**attrs).clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                error.message_dict if hasattr(error, "error_dict") else error.messages
            ) from error
        return attrs


class GoalProgressSerializer(serializers.Serializer):
    goal = GoalSerializer()
    value = serializers.DecimalField(max_digits=9, decimal_places=2)
    percent_complete = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    date = serializers.DateField(help_text="The user's local date.")


class GoalBenefitSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoalBenefit
        fields = ["goal_type", "text", "source_url"]


class WeightEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = WeightEntry
        fields = ["id", "weight_kg", "recorded_at"]
        read_only_fields = ["id"]
        extra_kwargs = {"recorded_at": {"required": False}}

    def validate_recorded_at(self, value):
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("The date of a weight entry cannot be in the future.")
        return value


class TargetLimitsSerializer(serializers.Serializer):
    recommended = serializers.IntegerField(allow_null=True)
    min = serializers.IntegerField(allow_null=True)
    max = serializers.IntegerField(allow_null=True)


class NutrientProgressSerializer(serializers.Serializer):
    nutrient_usda_id = serializers.IntegerField()
    name = serializers.CharField()
    unit = serializers.CharField()
    eaten = serializers.DecimalField(max_digits=12, decimal_places=2)
    target = serializers.DecimalField(max_digits=12, decimal_places=2)
    percent = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)


class GoalsPageSerializer(serializers.Serializer):
    """UC10: everything the goals page shows, in one response (one request keeps it fast)."""

    daily_goals = GoalProgressSerializer(many=True)
    long_term_goals = GoalProgressSerializer(many=True)
    maintenance_calories_kcal = serializers.IntegerField(allow_null=True)
    weight_history = WeightEntrySerializer(many=True)
    random_benefit = GoalBenefitSerializer(allow_null=True)
    # UC12: the recommended targets and the range a user may choose their own target in.
    calorie_target = TargetLimitsSerializer()
    protein_target = TargetLimitsSerializer()
    weight_loss_blocked_reason = serializers.CharField(allow_null=True)
    # UC10: today's vitamins and minerals, one by one (lowest percentage first).
    vitamins = NutrientProgressSerializer(many=True)


class HistoryDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    logged = serializers.BooleanField(help_text="False when nothing was checked off that day.")
    calories_kcal = serializers.DecimalField(max_digits=9, decimal_places=1)
    protein_g = serializers.DecimalField(max_digits=9, decimal_places=1)
    vitamins_percent = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)


class NutrientAverageSerializer(serializers.Serializer):
    nutrient_usda_id = serializers.IntegerField()
    name = serializers.CharField()
    unit = serializers.CharField()
    target = serializers.DecimalField(max_digits=12, decimal_places=2)
    average_eaten = serializers.DecimalField(max_digits=12, decimal_places=2)
    average_percent = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    days_below_half = serializers.IntegerField()


class HistorySerializer(serializers.Serializer):
    """Goals over time: daily calories, protein and vitamins; each nutrient's average."""

    days = HistoryDaySerializer(many=True)
    logged_days = serializers.IntegerField()
    calorie_target = serializers.IntegerField(allow_null=True)
    protein_target = serializers.IntegerField(allow_null=True)
    vitamins = NutrientAverageSerializer(many=True)


class UpdateGoalsSerializer(serializers.Serializer):
    """UC12: the full new set of goals. Replaces the active goals (old ones are kept inactive)."""

    goals = GoalSerializer(many=True)


class CalendarDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    complete = serializers.BooleanField()


class CalendarSerializer(serializers.Serializer):
    """UC11: from account creation to today, each day complete or incomplete."""

    account_created_on = serializers.DateField(help_text="In the user's timezone.")
    days = CalendarDaySerializer(many=True)
