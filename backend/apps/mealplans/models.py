from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models

from apps.foods.models import Food, FoodPortion, Recipe


class MealPlan(models.Model):
    """A week of meals for one user, or a saved weekly preset (UC7: insert a saved weekly plan).

    - A real week: is_preset=False and week_start = the Monday of that week (user's local dates).
      There is at most one per user per week.
    - A weekly preset: is_preset=True, week_start empty, and a name.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="meal_plans"
    )
    week_start = models.DateField(null=True, blank=True, help_text="Monday of the week.")
    is_preset = models.BooleanField(default=False)
    name = models.CharField(max_length=100, blank=True, help_text="Name of a weekly preset.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-week_start", "name"]
        constraints = [
            # MySQL allows several NULLs in a unique index, so presets (no week) are unaffected.
            models.UniqueConstraint(fields=["user", "week_start"], name="one_plan_per_user_week"),
            models.CheckConstraint(
                condition=models.Q(is_preset=True, week_start__isnull=True)
                | models.Q(is_preset=False, week_start__isnull=False),
                name="preset_has_no_week",
            ),
        ]

    def __str__(self) -> str:
        return self.name if self.is_preset else f"{self.user} week of {self.week_start}"


class Meal(models.Model):
    """One meal slot on one day of a plan, e.g. Tuesday breakfast (class diagram: Meal).

    The meal's date is week_start + day_of_week, in the user's own timezone.
    """

    class MealType(models.TextChoices):
        BREAKFAST = "breakfast", "Breakfast"
        LUNCH = "lunch", "Lunch"
        DINNER = "dinner", "Dinner"
        SNACK = "snack", "Snack"
        OTHER = "other", "Other"

    plan = models.ForeignKey(MealPlan, on_delete=models.CASCADE, related_name="meals")
    day_of_week = models.PositiveSmallIntegerField(
        validators=[MaxValueValidator(6)], help_text="0 = Monday ... 6 = Sunday."
    )
    position = models.PositiveSmallIntegerField(default=0, help_text="Order within the day.")
    meal_type = models.CharField(max_length=10, choices=MealType.choices, default=MealType.OTHER)
    name = models.CharField(max_length=50, help_text='Free text shown to the user, e.g. "Snack 2"')

    class Meta:
        ordering = ["day_of_week", "position", "id"]

    def __str__(self) -> str:
        return f"{self.name} (day {self.day_of_week})"


class MealItem(models.Model):
    """One food in a meal. `checked_at` set = the user ate it (UC9), empty = not eaten. Only
    eaten items count toward progress, and a day is complete when at least one item is eaten."""

    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="items")
    # RESTRICT: a food used in a plan cannot be deleted on its own (archive it instead), but
    # deleting a whole account removes the user's custom foods and their meal items together.
    food = models.ForeignKey(Food, on_delete=models.RESTRICT, related_name="+")
    quantity_g = models.DecimalField(
        max_digits=7, decimal_places=1, help_text="Always in grams, even if a portion was picked."
    )
    portion = models.ForeignKey(
        FoodPortion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text='The household measure the user picked (e.g. "1 cup"), if any.',
    )
    from_recipe = models.ForeignKey(
        Recipe,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Set when this item was copied from a recipe (UC7), to group it on screen.",
    )
    position = models.PositiveSmallIntegerField(default=0)
    checked_at = models.DateTimeField(
        null=True, blank=True, db_index=True, help_text="When the user checked it off (UC9)."
    )

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return f"{self.quantity_g} g {self.food}"

    @property
    def checked(self) -> bool:
        return self.checked_at is not None
