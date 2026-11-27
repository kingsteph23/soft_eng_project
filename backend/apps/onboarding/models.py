from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.accounts.models import User
from apps.foods.models import Allergen, DietaryRestriction, Food

IMPORTANCE_VALIDATORS = [MinValueValidator(0), MaxValueValidator(5)]


def importance_field(goal: str) -> models.PositiveSmallIntegerField:
    return models.PositiveSmallIntegerField(
        default=0,
        validators=IMPORTANCE_VALIDATORS,
        help_text=f"How much the user cares about {goal}: 0 (not at all) to 5 (very much).",
    )


class SurveyResponse(models.Model):
    """UC4 Take Dietary Survey. One row per time the survey is taken.

    Retaking the survey adds a new row, so history is kept; the newest row is the current one.
    All measurements are metric (kg, cm); the frontend may convert for display.
    """

    class Sex(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        UNSPECIFIED = "unspecified", "Prefer not to say"

    class ActivityLevel(models.TextChoices):
        SEDENTARY = "sedentary", "Sedentary"
        LIGHT = "light", "Lightly active"
        MODERATE = "moderate", "Moderately active"
        ACTIVE = "active", "Active"
        VERY_ACTIVE = "very_active", "Very active"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="survey_responses"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # Significance of each goal type
    weight_change_importance = importance_field("weight change")
    muscle_change_importance = importance_field("muscle change")
    daily_vitamins_importance = importance_field("daily vitamins")
    new_foods_importance = importance_field("trying new foods")
    taste_importance = importance_field("taste")

    # For estimating maintenance calories. Age is NOT asked again: it is computed from
    # user.date_of_birth (collected at registration, 18+ only), so it never goes stale.
    sex = models.CharField(
        max_length=16,
        choices=Sex.choices,
        default=Sex.UNSPECIFIED,
        help_text="Used by the calorie estimate formula and for vitamin targets. Not in the "
        "design document; added because standard formulas depend on it.",
    )
    height_cm = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        validators=[MinValueValidator(Decimal("100")), MaxValueValidator(Decimal("250"))],
    )
    weight_kg = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("30")), MaxValueValidator(Decimal("350"))],
        help_text="Also saved as the first body weight entry.",
    )
    activity_level = models.CharField(max_length=16, choices=ActivityLevel.choices)

    # Health rule (common/health.py): no weight-loss goals during pregnancy or breastfeeding,
    # and vitamin targets use the pregnancy/lactation reference values.
    pregnant_or_breastfeeding = models.BooleanField(default=False)

    # Food preferences: links to real rows (not free text), so the plan generator can act on them.
    # Each survey keeps its own selections, so retaking the survey preserves the old answers.
    allergies = models.ManyToManyField(Allergen, blank=True, related_name="+")
    dietary_restrictions = models.ManyToManyField(DietaryRestriction, blank=True, related_name="+")
    avoided_ingredients = models.ManyToManyField(Food, blank=True, related_name="+")
    favorite_foods = models.ManyToManyField(Food, blank=True, related_name="+")
    available_foods = models.ManyToManyField(Food, blank=True, related_name="+")

    # Desired meal structure: JSON list of meal slots, see MealSlotSerializer for the shape.
    meal_structure = models.JSONField(default=list, blank=True)

    # UC3 Select Planning Mode (copied to user.planning_mode when the survey is saved)
    planning_mode = models.CharField(max_length=16, choices=User.PlanningMode.choices)

    class Meta:
        ordering = ["-created_at"]
        get_latest_by = "created_at"

    def __str__(self) -> str:
        return f"Survey by {self.user} on {self.created_at:%Y-%m-%d}"
