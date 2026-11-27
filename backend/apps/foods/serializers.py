from rest_framework import serializers

from .models import Food, MealPreset, MealPresetItem


class FoodSerializer(serializers.ModelSerializer):
    """A food in lists and search results. Nutrition values are per 100 g."""

    class Meta:
        model = Food
        fields = [
            "id",
            "source",
            "fdc_id",
            "name",
            "category",
            "calories_kcal",
            "protein_g",
            "carbs_g",
            "fat_g",
            "fiber_g",
            "sugar_g",
            "sodium_mg",
            "default_serving_g",
        ]
        read_only_fields = ["id", "source", "fdc_id"]


class FoodNutrientDetailSerializer(serializers.Serializer):
    name = serializers.CharField(source="nutrient.name")
    unit_name = serializers.CharField(source="nutrient.unit_name")
    amount = serializers.DecimalField(max_digits=12, decimal_places=4)


class FoodDetailSerializer(FoodSerializer):
    """One food with all of its nutrients (vitamins, minerals, ...)."""

    nutrients = FoodNutrientDetailSerializer(many=True, read_only=True)

    class Meta(FoodSerializer.Meta):
        fields = FoodSerializer.Meta.fields + ["nutrients"]


class CustomIngredientSerializer(FoodSerializer):
    """UC8 request body for a custom ingredient. Values are per 100 g."""

    class Meta(FoodSerializer.Meta):
        extra_kwargs = {"calories_kcal": {"required": True}}


class MealPresetItemSerializer(serializers.ModelSerializer):
    food = FoodSerializer(read_only=True)
    food_id = serializers.PrimaryKeyRelatedField(
        source="food", queryset=Food.objects.all(), write_only=True
    )

    class Meta:
        model = MealPresetItem
        fields = ["id", "food", "food_id", "quantity_g", "position"]


class MealPresetSerializer(serializers.ModelSerializer):
    """UC8 custom meal: a name and its ingredients."""

    items = MealPresetItemSerializer(many=True)

    class Meta:
        model = MealPreset
        fields = ["id", "name", "items", "created_at"]
        read_only_fields = ["id", "created_at"]
