from rest_framework import serializers

from .models import SurveyResponse


class MealSlotSerializer(serializers.Serializer):
    """One meal in the user's desired meal structure, with calorie and macronutrient ranges."""

    name = serializers.CharField(max_length=50, help_text='e.g. "Breakfast"')
    calories_min = serializers.IntegerField(min_value=0)
    calories_max = serializers.IntegerField(min_value=0)
    protein_g_min = serializers.IntegerField(min_value=0, required=False)
    protein_g_max = serializers.IntegerField(min_value=0, required=False)
    carbs_g_min = serializers.IntegerField(min_value=0, required=False)
    carbs_g_max = serializers.IntegerField(min_value=0, required=False)
    fat_g_min = serializers.IntegerField(min_value=0, required=False)
    fat_g_max = serializers.IntegerField(min_value=0, required=False)


class SurveyResponseSerializer(serializers.ModelSerializer):
    """UC4 request and response body."""

    allergies = serializers.ListField(child=serializers.CharField(), required=False)
    dietary_restrictions = serializers.ListField(child=serializers.CharField(), required=False)
    avoided_ingredients = serializers.ListField(child=serializers.CharField(), required=False)
    favorite_foods = serializers.ListField(child=serializers.CharField(), required=False)
    available_foods = serializers.ListField(child=serializers.CharField(), required=False)
    meal_structure = MealSlotSerializer(many=True, required=False)

    class Meta:
        model = SurveyResponse
        exclude = ["user"]
        read_only_fields = ["id", "created_at"]
