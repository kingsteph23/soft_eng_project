from rest_framework import serializers

from apps.foods.models import Food
from apps.foods.services import foods_visible_to

from .models import SurveyResponse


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


FOOD_LIST_FIELDS = ("avoided_ingredients", "favorite_foods", "available_foods")


class SurveyResponseSerializer(serializers.ModelSerializer):
    """UC4 request and response body.

    allergies / dietary_restrictions: ids from GET /api/allergens/ and /api/dietary-restrictions/.
    avoided_ingredients / favorite_foods / available_foods: food ids from the food database.
    """

    meal_structure = MealSlotSerializer(many=True, required=False)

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
