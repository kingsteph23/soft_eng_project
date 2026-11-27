from django.conf import settings
from django.db import models


def nutrition_field(help_text: str) -> models.DecimalField:
    return models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True, help_text=help_text
    )


class Nutrient(models.Model):
    """A nutrient as defined by USDA FoodData Central (e.g. 1162 = Vitamin C, mg)."""

    usda_id = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=255)
    unit_name = models.CharField(max_length=20)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.unit_name})"


class Food(models.Model):
    """One food: either imported from USDA, or a user's custom ingredient (UC8).

    All nutrition values are per 100 g. A user can see every USDA food plus their own
    custom foods, never other users' custom foods.
    The main macronutrients are columns (fast to sum for plans and progress); everything
    else, such as vitamins, is in FoodNutrient.
    """

    class Source(models.TextChoices):
        USDA = "usda", "USDA FoodData Central"
        CUSTOM = "custom", "Custom ingredient"

    source = models.CharField(max_length=10, choices=Source.choices, db_index=True)
    fdc_id = models.PositiveIntegerField(
        unique=True, null=True, blank=True, help_text="USDA FoodData Central id (USDA foods)."
    )
    usda_data_type = models.CharField(
        max_length=32, blank=True, help_text="e.g. foundation_food or sr_legacy_food."
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_foods",
        help_text="The user who created this custom ingredient. Empty for USDA foods.",
    )
    name = models.CharField(max_length=255, db_index=True)
    category = models.CharField(max_length=255, blank=True)

    calories_kcal = nutrition_field("Energy, kcal per 100 g.")
    protein_g = nutrition_field("Protein, g per 100 g.")
    carbs_g = nutrition_field("Carbohydrate, g per 100 g.")
    fat_g = nutrition_field("Total fat, g per 100 g.")
    fiber_g = nutrition_field("Dietary fiber, g per 100 g.")
    sugar_g = nutrition_field("Total sugars, g per 100 g.")
    sodium_mg = nutrition_field("Sodium, mg per 100 g.")

    default_serving_g = models.DecimalField(
        max_digits=7, decimal_places=1, default=100, help_text="Suggested amount, in grams."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(source="usda", owner__isnull=True)
                | models.Q(source="custom", owner__isnull=False),
                name="food_owner_matches_source",
            )
        ]

    def __str__(self) -> str:
        return self.name


class FoodNutrient(models.Model):
    """Amount of one nutrient in one food, per 100 g."""

    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="nutrients")
    nutrient = models.ForeignKey(Nutrient, on_delete=models.CASCADE, related_name="+")
    amount = models.DecimalField(max_digits=12, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["food", "nutrient"], name="unique_food_nutrient")
        ]

    def __str__(self) -> str:
        return f"{self.food}: {self.amount} {self.nutrient}"


class MealPreset(models.Model):
    """UC8: a saved custom meal (a named list of foods) a user can insert into a meal slot."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="meal_presets"
    )
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class MealPresetItem(models.Model):
    preset = models.ForeignKey(MealPreset, on_delete=models.CASCADE, related_name="items")
    food = models.ForeignKey(Food, on_delete=models.PROTECT, related_name="+")
    quantity_g = models.DecimalField(max_digits=7, decimal_places=1)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return f"{self.quantity_g} g {self.food}"
