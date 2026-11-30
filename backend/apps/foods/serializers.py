from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import (
    Allergen,
    DietaryRestriction,
    Food,
    FoodIngredient,
    FoodPortion,
    Recipe,
    RecipeIngredient,
)


class FoodPortionSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodPortion
        fields = ["id", "description", "gram_weight", "position"]
        read_only_fields = ["id"]


class FoodSerializer(serializers.ModelSerializer):
    """A food in lists and search results. Nutrition values are per 100 g."""

    class Meta:
        model = Food
        fields = [
            "id",
            "source",
            "fdc_id",
            "name",
            "brand",
            "category",
            "calories_kcal",
            "protein_g",
            "carbs_g",
            "fat_g",
            "fiber_g",
            "sugar_g",
            "sodium_mg",
            "is_archived",
        ]
        read_only_fields = ["id", "source", "fdc_id", "is_archived"]


class FoodNutrientDetailSerializer(serializers.Serializer):
    name = serializers.CharField(source="nutrient.name")
    unit_name = serializers.CharField(source="nutrient.unit_name")
    amount = serializers.DecimalField(max_digits=12, decimal_places=4)


class FoodIngredientSerializer(serializers.ModelSerializer):
    ingredient_id = serializers.IntegerField(allow_null=True)

    class Meta:
        model = FoodIngredient
        fields = ["ingredient_id", "usda_code", "description", "gram_weight", "position"]


class FoodDetailSerializer(FoodSerializer):
    """One food with its household portions, ingredients (USDA mixed dishes) and all nutrients."""

    portions = FoodPortionSerializer(many=True, read_only=True)
    ingredients = FoodIngredientSerializer(many=True, read_only=True)
    nutrients = FoodNutrientDetailSerializer(many=True, read_only=True)

    class Meta(FoodSerializer.Meta):
        fields = FoodSerializer.Meta.fields + ["portions", "ingredients", "nutrients"]


class CustomFoodSerializer(FoodSerializer):
    """UC8 request body for a custom ingredient. Nutrition values are per 100 g."""

    portions = FoodPortionSerializer(many=True, required=False)

    class Meta(FoodSerializer.Meta):
        fields = FoodSerializer.Meta.fields + ["portions"]
        extra_kwargs = {"calories_kcal": {"required": True}}


class RecipeIngredientSerializer(serializers.ModelSerializer):
    food = FoodSerializer(read_only=True)
    # The food's household measures, so amounts can be shown as "1 cup" instead of grams.
    food_portions = FoodPortionSerializer(source="food.portions", many=True, read_only=True)
    food_id = serializers.PrimaryKeyRelatedField(
        source="food", queryset=Food.objects.all(), write_only=True
    )
    portion_id = serializers.PrimaryKeyRelatedField(
        source="portion",
        queryset=FoodPortion.objects.all(),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = RecipeIngredient
        fields = ["id", "food", "food_id", "food_portions", "quantity_g", "portion_id", "position"]
        read_only_fields = ["id"]


class RecipeSerializer(serializers.ModelSerializer):
    """UC8 custom meal / Recipe Database entry. `is_shared` = written by an administrator."""

    ingredients = RecipeIngredientSerializer(many=True)
    nutrition = serializers.SerializerMethodField(
        help_text="Computed from the ingredients: {total: {...}, per_serving: {...}}, each with "
        "calories_kcal, protein_g, carbs_g, fat_g."
    )

    class Meta:
        model = Recipe
        fields = [
            "id",
            "name",
            "instructions",
            "servings",
            "prep_time_minutes",
            "ingredients",
            "nutrition",
            "is_shared",
            "is_archived",
            "created_at",
        ]
        read_only_fields = ["id", "is_shared", "is_archived", "created_at"]

    @extend_schema_field(serializers.DictField())
    def get_nutrition(self, recipe: Recipe) -> dict:
        from .services import recipe_nutrition  # avoid a circular import

        return recipe_nutrition(recipe)


class RatingSerializer(serializers.Serializer):
    """1-5 stars for a food or a recipe (0 or null removes the rating)."""

    food_id = serializers.IntegerField(required=False, allow_null=True)
    recipe_id = serializers.IntegerField(required=False, allow_null=True)
    stars = serializers.IntegerField(min_value=0, max_value=5, allow_null=True)


class AllergenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Allergen
        fields = ["id", "code", "name"]


class DietaryRestrictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DietaryRestriction
        fields = ["id", "code", "name"]
