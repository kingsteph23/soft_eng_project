"""Foods, their nutrition, portions and ingredients; recipes; allergen and diet reference lists.

Shared vs per-user (the same pattern everywhere in this app):
- `owner` empty  -> shared: everyone can see it (USDA foods, admin-written recipes).
- `owner` set    -> private: only that user can see it (custom foods, the user's own recipes).
Always query through the helpers in services.py, which apply this rule.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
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
    """One food: imported from USDA, or a user's custom food (UC8).

    All nutrition values are per 100 g. The 7 main values are columns here (fast to sum for plans
    and progress) and are stored ONLY here; FoodNutrient holds the vitamins and minerals.
    A USDA "mixed dish" (e.g. a sandwich) also lists its ingredients in FoodIngredient, for
    information; its nutrition is USDA's own (measured after cooking).
    """

    class Source(models.TextChoices):
        USDA = "usda", "USDA FoodData Central"
        CUSTOM = "custom", "Custom ingredient"

    source = models.CharField(max_length=10, choices=Source.choices, db_index=True)
    fdc_id = models.PositiveIntegerField(
        unique=True, null=True, blank=True, help_text="USDA FoodData Central id (USDA foods)."
    )
    usda_data_type = models.CharField(
        max_length=32,
        blank=True,
        help_text="sr_legacy_food, survey_fndds_food or foundation_food (USDA foods).",
    )
    usda_code = models.CharField(
        max_length=20,
        blank=True,
        db_index=True,
        help_text="USDA's older code: the NDB number (SR Legacy) or food code (FNDDS). FNDDS "
        "ingredient lists refer to foods by this code, not by fdc_id.",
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
    brand = models.CharField(
        max_length=255, blank=True, help_text="Brand, for custom foods (class diagram: brand)."
    )
    category = models.CharField(max_length=255, blank=True)

    calories_kcal = nutrition_field("Energy, kcal per 100 g.")
    protein_g = nutrition_field("Protein, g per 100 g.")
    carbs_g = nutrition_field("Carbohydrate, g per 100 g.")
    fat_g = nutrition_field("Total fat, g per 100 g.")
    fiber_g = nutrition_field("Dietary fiber, g per 100 g.")
    sugar_g = nutrition_field("Total sugars, g per 100 g.")
    sodium_mg = nutrition_field("Sodium, mg per 100 g.")

    is_archived = models.BooleanField(
        default=False,
        help_text="Hidden from search and pickers, but kept so past plans and progress stay "
        "correct. Custom foods are archived instead of deleted.",
    )
    exclude_from_plans = models.BooleanField(
        default=False,
        help_text="Never suggest this food in automatic plans (users can still add it by hand). "
        "For the odd food whose category would otherwise allow it.",
    )
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Editing the nutrition of a custom food that is already used in a plan creates "
        "a new version and archives the old one, so past days keep their original numbers.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            # Database guarantee: a USDA (shared) food never has an owner.
            # "A custom food always has an owner" is checked in clean() instead: on MySQL, Django
            # deletes a user by first emptying nullable links, which a database rule would block.
            # Visibility never relies on owner being empty (see services.foods_visible_to), so a
            # custom food without an owner would be visible to nobody, never to everyone.
            models.CheckConstraint(
                condition=models.Q(source="custom") | models.Q(owner__isnull=True),
                name="usda_food_has_no_owner",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.brand})" if self.brand else self.name

    def clean(self) -> None:
        if self.source == self.Source.CUSTOM and self.owner_id is None:
            raise ValidationError({"owner": "A custom food must belong to a user."})


class FoodNutrient(models.Model):
    """Amount of one vitamin or mineral in one food, per 100 g.

    Only the micronutrients the app uses are stored (see TRACKED_MICRONUTRIENTS in the import
    command); the 7 main values live on Food itself, so nothing is stored twice.
    """

    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="nutrients")
    nutrient = models.ForeignKey(Nutrient, on_delete=models.CASCADE, related_name="+")
    amount = models.DecimalField(max_digits=12, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["food", "nutrient"], name="unique_food_nutrient")
        ]

    def __str__(self) -> str:
        return f"{self.food}: {self.amount} {self.nutrient}"


class FoodPortion(models.Model):
    """A household measure for a food, e.g. "1 cup, chopped" = 160 g.

    Imported from USDA's food_portion table, or entered by the user for a custom food.
    Lets users choose "1 cup" instead of typing grams; amounts are still stored in grams.
    """

    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="portions")
    usda_portion_id = models.PositiveIntegerField(
        unique=True,
        null=True,
        blank=True,
        help_text="USDA food_portion id (USDA portions). Lets a re-import update in place, so "
        "meal items that use a portion keep it.",
    )
    description = models.CharField(max_length=255, help_text='e.g. "1 cup, chopped"')
    gram_weight = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(0)]
    )
    position = models.PositiveSmallIntegerField(default=0, help_text="Display order.")

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return f"{self.food}: {self.description} = {self.gram_weight} g"


class FoodIngredient(models.Model):
    """One ingredient of a USDA mixed dish (FNDDS "input foods"), e.g. bread in a sandwich.

    Reference data showing what a dish is made of, in USDA's recipe amounts. It is NOT used to
    compute the dish's nutrition: USDA's values for the dish already account for cooking (water
    loss, nutrient retention), so they differ from a plain sum of the raw ingredients.
    `ingredient` links to the ingredient's own Food row (matched by usda_code) when it was
    imported; `description` keeps USDA's name either way.
    """

    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="ingredients")
    ingredient = models.ForeignKey(
        Food, on_delete=models.SET_NULL, null=True, blank=True, related_name="used_in"
    )
    usda_code = models.CharField(
        max_length=20, blank=True, help_text="USDA's code for the ingredient (NDB or food code)."
    )
    description = models.CharField(max_length=255)
    gram_weight = models.DecimalField(max_digits=9, decimal_places=2)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return f"{self.food}: {self.gram_weight} g {self.description}"


class Recipe(models.Model):
    """UC8 custom meal / the state diagram's Recipe Database (class diagram: Recipe).

    is_shared = a recipe written by an administrator, browsable by everyone (owner empty).
    otherwise  = a user's private recipe (owner set).
    Visibility never relies on "owner is empty" alone (same reason as Food).
    Inserting a recipe into a meal (UC7) COPIES its ingredients into the meal, so later edits
    to the recipe never change past weeks.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="recipes",
        help_text="The user who owns this private recipe. Empty for shared recipes.",
    )
    is_shared = models.BooleanField(
        default=False, help_text="Shared Recipe Database entry, set by administrators only."
    )
    name = models.CharField(max_length=150)
    instructions = models.TextField(blank=True)
    servings = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    prep_time_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(is_shared=False) | models.Q(owner__isnull=True),
                name="shared_recipe_has_no_owner",
            )
        ]

    def __str__(self) -> str:
        return self.name


class RecipeIngredient(models.Model):
    """One ingredient line of a recipe. The amount is for the whole recipe (all servings).
    A recipe's nutrition is always COMPUTED from its ingredients, never typed in."""

    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="ingredients")
    food = models.ForeignKey(Food, on_delete=models.RESTRICT, related_name="+")
    quantity_g = models.DecimalField(max_digits=8, decimal_places=1)
    portion = models.ForeignKey(
        FoodPortion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="The household measure the user picked, if any. quantity_g is always set.",
    )
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return f"{self.recipe}: {self.quantity_g} g {self.food}"


class Allergen(models.Model):
    """One of the major food allergens, chosen in the dietary survey (UC4).

    USDA's generic foods do not list allergens, so the plan generator excludes foods whose name
    or category contains one of `match_keywords`. This is a best-effort filter: the app must tell
    users to check ingredients themselves. Administrators maintain the keywords.
    """

    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    match_keywords = models.JSONField(
        default=list, blank=True, help_text='Lower-case words, e.g. ["peanut"].'
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class DietaryRestriction(models.Model):
    """A diet chosen in the survey (UC4), e.g. vegetarian.

    The plan generator excludes foods whose name or category contains one of
    `excluded_keywords` (best effort; administrators maintain the list).
    """

    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    excluded_keywords = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Rating(models.Model):
    """A user's 1-5 stars for a food or a recipe. Automatic plans learn from them: 5 and 4 stars
    come up more often, 2 stars rarely, 1 star never; and the average rating of a kind of food
    (its category) nudges similar foods the user has not rated yet."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings"
    )
    food = models.ForeignKey(
        Food, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    recipe = models.ForeignKey(
        Recipe, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    stars = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(food__isnull=False, recipe__isnull=True)
                | models.Q(food__isnull=True, recipe__isnull=False),
                name="rating_is_for_a_food_or_a_recipe",
            ),
            # One rating per user per food, and per user per recipe (NULLs do not clash).
            models.UniqueConstraint(fields=["user", "food"], name="one_rating_per_food"),
            models.UniqueConstraint(fields=["user", "recipe"], name="one_rating_per_recipe"),
        ]

    def __str__(self) -> str:
        return f"{self.user}: {self.stars} stars for {self.food or self.recipe}"
