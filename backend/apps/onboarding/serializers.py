from decimal import Decimal

from rest_framework import serializers

from apps.foods.models import Food
from apps.foods.roles import GROUPS, MAX_PER_GROUP
from apps.foods.services import foods_visible_to
from common.health import MAX_WEIGHT_LOSS_KG_PER_WEEK, weight_loss_blocked_reason

from .models import SurveyResponse


class MealGroupSerializer(serializers.Serializer):
    """One kind of food in a meal and how many of it, e.g. Side 1-2 (see foods/roles.py)."""

    group = serializers.ChoiceField(choices=list(GROUPS.items()))
    min = serializers.IntegerField(min_value=0, max_value=MAX_PER_GROUP)
    max = serializers.IntegerField(min_value=0, max_value=MAX_PER_GROUP)

    def validate(self, attrs):
        if attrs["min"] > attrs["max"]:
            raise serializers.ValidationError(f"{attrs['group']}: minimum above maximum.")
        return attrs


class MealSlotSerializer(serializers.Serializer):
    """One meal in the user's desired meal structure, with calorie and macronutrient ranges."""

    name = serializers.CharField(max_length=50, help_text='e.g. "Breakfast"')
    meal_type = serializers.ChoiceField(
        choices=["breakfast", "lunch", "dinner", "snack", "other"], default="other"
    )
    calories_min = serializers.IntegerField(min_value=0)
    calories_max = serializers.IntegerField(min_value=0)
    protein_g_min = serializers.IntegerField(min_value=0, required=False)
    protein_g_max = serializers.IntegerField(min_value=0, required=False)
    carbs_g_min = serializers.IntegerField(min_value=0, required=False)
    carbs_g_max = serializers.IntegerField(min_value=0, required=False)
    fat_g_min = serializers.IntegerField(min_value=0, required=False)
    fat_g_max = serializers.IntegerField(min_value=0, required=False)
    groups = MealGroupSerializer(
        many=True,
        required=False,
        help_text="What the meal is made of, each with a min-max count. Empty = the default for "
        "its meal type (foods/roles.py DEFAULT_GROUPS).",
    )

    def validate_groups(self, groups):
        if groups and sum(g["max"] for g in groups) == 0:
            raise serializers.ValidationError("A meal needs at least one food.")
        if len({g["group"] for g in groups}) != len(groups):
            raise serializers.ValidationError("Each group can appear once per meal.")
        return groups


FOOD_LIST_FIELDS = ("avoided_ingredients", "favorite_foods", "available_foods")


class SurveyResponseSerializer(serializers.ModelSerializer):
    """UC4 request and response body.

    allergies / dietary_restrictions: ids from GET /api/allergens/ and /api/dietary-restrictions/.
    avoided_ingredients / favorite_foods / available_foods: food ids from the food database.
    """

    meal_structure = MealSlotSerializer(many=True, required=False)
    # Not stored on the survey: used to create the weight-change goal (health rules apply:
    # loss is capped at 0.9 kg/week and blocked when underweight or pregnant/breastfeeding).
    weight_direction = serializers.ChoiceField(
        choices=["lose", "maintain", "gain"], default="maintain", write_only=True
    )
    weekly_rate_kg = serializers.DecimalField(
        max_digits=4,
        decimal_places=2,
        min_value=Decimal("0"),
        max_value=Decimal("1"),
        required=False,
        allow_null=True,
        write_only=True,
        help_text="kg per week for lose/gain. Weight loss is limited to 0.9 kg (2 lb) per week.",
    )

    class Meta:
        model = SurveyResponse
        exclude = ["user"]
        read_only_fields = ["id", "created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only foods this user may see can be chosen (never another user's custom food).
        request = self.context.get("request")
        for name in FOOD_LIST_FIELDS:
            self.fields[name].child_relation.queryset = (
                foods_visible_to(request.user) if request else Food.objects.none()
            )

    def validate(self, attrs):
        if attrs.get("weight_direction") == "lose":
            rate = attrs.get("weekly_rate_kg")
            if rate is None or rate <= 0:
                raise serializers.ValidationError(
                    {"weekly_rate_kg": "Choose how many kg per week you want to lose."}
                )
            if rate > MAX_WEIGHT_LOSS_KG_PER_WEEK:
                raise serializers.ValidationError(
                    {"weekly_rate_kg": "Weight loss is limited to 0.9 kg (2 lb) per week."}
                )
            reason = weight_loss_blocked_reason(
                weight_kg=attrs["weight_kg"],
                height_cm=attrs["height_cm"],
                pregnant_or_breastfeeding=attrs.get("pregnant_or_breastfeeding", False),
            )
            if reason:
                raise serializers.ValidationError({"weight_direction": reason})
        for slot in attrs.get("meal_structure", []):
            for macro in ("protein_g", "carbs_g", "fat_g"):
                low, high = slot.get(f"{macro}_min"), slot.get(f"{macro}_max")
                if low is not None and high is not None and low > high:
                    raise serializers.ValidationError(
                        {"meal_structure": f"{slot['name']}: {macro} minimum above maximum."}
                    )
            if slot["calories_min"] > slot["calories_max"]:
                raise serializers.ValidationError(
                    {"meal_structure": f"{slot['name']}: minimum calories above maximum."}
                )
        return attrs

    def create(self, validated_data):
        # The weight-goal fields are not survey columns (services.submit_survey uses them).
        validated_data.pop("weight_direction", None)
        validated_data.pop("weekly_rate_kg", None)
        return super().create(validated_data)
