from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from common.health import MAX_WEIGHT_LOSS_KG_PER_WEEK, MINIMUM_AGE


class GoalType(models.TextChoices):
    """Goal types from the dietary survey (UC4), plus daily nutrition targets."""

    WEIGHT_CHANGE = "weight_change", "Weight change"
    MUSCLE_CHANGE = "muscle_change", "Muscle change"
    DAILY_VITAMINS = "daily_vitamins", "Daily vitamins"
    NEW_FOODS = "new_foods", "Trying new foods"
    TASTE = "taste", "Taste"
    DAILY_CALORIES = "daily_calories", "Daily calories"
    DAILY_PROTEIN = "daily_protein", "Daily protein"


class Goal(models.Model):
    """One daily or long-term goal (UC10, UC12).

    Goals are never edited in place: UC12 saves new rows "with the current date and time" and
    marks the old ones inactive, so the history of goals is kept. Active goals are the current ones.
    """

    class Horizon(models.TextChoices):
        DAILY = "daily", "Daily"
        LONG_TERM = "long_term", "Long-term"

    class Direction(models.TextChoices):
        LOSE = "lose", "Lose"
        MAINTAIN = "maintain", "Maintain"
        GAIN = "gain", "Gain"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="goals"
    )
    goal_type = models.CharField(max_length=32, choices=GoalType.choices)
    horizon = models.CharField(max_length=16, choices=Horizon.choices)
    target_value = models.DecimalField(
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="e.g. 70 (kg) or 2200 (kcal)",
    )
    unit = models.CharField(max_length=20, blank=True, help_text='e.g. "kg", "kcal", "g"')
    importance = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(0), MaxValueValidator(5)]
    )
    # Weight-change goals only (health rules in common/health.py).
    direction = models.CharField(
        max_length=10, choices=Direction.choices, blank=True, help_text="Weight goals only."
    )
    weekly_rate_kg = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Planned change per week (kg, always positive). Weight loss is capped at "
        "0.9 kg (2 lb) per week (CDC).",
    )
    is_custom_target = models.BooleanField(
        default=False,
        help_text="Daily calories/protein: True when the user typed their own target (UC12). "
        "Otherwise the app keeps the recommended target up to date.",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-is_active", "horizon", "goal_type", "-created_at"]

    def __str__(self) -> str:
        return f"{self.user}: {self.get_goal_type_display()} ({self.get_horizon_display()})"

    def clean(self) -> None:
        is_weight = self.goal_type == GoalType.WEIGHT_CHANGE
        if not is_weight and (self.direction or self.weekly_rate_kg is not None):
            raise ValidationError("Direction and weekly rate apply to weight-change goals only.")
        if is_weight and not self.direction:
            raise ValidationError({"direction": "Choose lose, maintain or gain."})
        if (
            self.direction == self.Direction.LOSE
            and self.weekly_rate_kg is not None
            and self.weekly_rate_kg > MAX_WEIGHT_LOSS_KG_PER_WEEK
        ):
            raise ValidationError(
                {"weekly_rate_kg": "Weight loss is limited to 0.9 kg (2 lb) per week."}
            )


class GoalBenefit(models.Model):
    """UC10: a short text about why a goal type matters; one is shown at random on the goals page.
    Written and maintained by administrators in the Django admin panel."""

    goal_type = models.CharField(max_length=32, choices=GoalType.choices)
    text = models.TextField()
    source_url = models.URLField(blank=True, help_text="Where the claim comes from.")

    def __str__(self) -> str:
        return f"{self.get_goal_type_display()}: {self.text[:50]}"


class WeightEntry(models.Model):
    """UC14 Record Body Weight (the survey's weight is the first entry)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="weight_entries"
    )
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2)
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-recorded_at"]
        verbose_name_plural = "weight entries"

    def __str__(self) -> str:
        return f"{self.user}: {self.weight_kg} kg on {self.recorded_at:%Y-%m-%d}"


class GoalProgress(models.Model):
    """UC13 output (class diagram: Progress(date, percentage)).

    ONE row per goal per day, in the user's local dates. Recalculating progress updates today's
    row in place (update_or_create), so the table grows by one row per goal per day, not per
    check-off, and still keeps a day-by-day history. The user is reached through goal.user.
    """

    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="progress")
    date = models.DateField(help_text="The user's local date.")
    value = models.DecimalField(max_digits=9, decimal_places=2, help_text="Value on that day.")
    percent_complete = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, help_text="0-100, when it applies."
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        get_latest_by = "date"
        verbose_name_plural = "goal progress"
        constraints = [
            models.UniqueConstraint(fields=["goal", "date"], name="one_progress_row_per_goal_day")
        ]

    def __str__(self) -> str:
        return f"{self.goal}: {self.value} on {self.date}"


class MaintenanceEstimate(models.Model):
    """Estimated maintenance calories. First from the survey (UC4), then updated weekly (UC5)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="maintenance_estimates"
    )
    week_start = models.DateField(help_text="Monday of the week this estimate applies to.")
    calories_kcal = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-week_start"]
        get_latest_by = "week_start"
        constraints = [
            models.UniqueConstraint(fields=["user", "week_start"], name="one_estimate_per_week")
        ]

    def __str__(self) -> str:
        return f"{self.user}: {self.calories_kcal} kcal from {self.week_start}"


class NutrientTarget(models.Model):
    """Daily reference values for the "daily vitamins" goal (shared reference data).

    One row per nutrient x sex x age range x life stage, as in the NIH Office of Dietary
    Supplements fact sheets (https://ods.od.nih.gov/factsheets/list-VitaminsMinerals/):
    - `daily_target`: the RDA, or the AI where no RDA exists (`target_kind`).
    - `upper_limit`: the UL (tolerable upper intake), when one exists. Note: for some nutrients
      the UL only covers supplements and fortified foods; record that in `notes`.
    Administrators enter these from the fact sheets, citing the page in `source_url`.
    The app only serves adults, so age ranges start at 18.
    """

    class Sex(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"

    class LifeStage(models.TextChoices):
        GENERAL = "general", "General"
        PREGNANT = "pregnant", "Pregnancy"
        LACTATING = "lactating", "Lactation"

    class TargetKind(models.TextChoices):
        RDA = "rda", "RDA (Recommended Dietary Allowance)"
        AI = "ai", "AI (Adequate Intake)"

    nutrient_usda_id = models.PositiveIntegerField(
        help_text="USDA nutrient id, e.g. 1162 = Vitamin C (see TRACKED_MICRONUTRIENTS)."
    )
    nutrient_name = models.CharField(max_length=100)
    unit = models.CharField(max_length=10, help_text="Same unit as USDA's value, e.g. mg or µg.")
    sex = models.CharField(max_length=10, choices=Sex.choices)
    age_min = models.PositiveSmallIntegerField(validators=[MinValueValidator(MINIMUM_AGE)])
    age_max = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Inclusive. Empty = no upper age (e.g. 71+)."
    )
    life_stage = models.CharField(
        max_length=10, choices=LifeStage.choices, default=LifeStage.GENERAL
    )
    daily_target = models.DecimalField(max_digits=10, decimal_places=3)
    target_kind = models.CharField(max_length=5, choices=TargetKind.choices)
    upper_limit = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    source_url = models.URLField()

    class Meta:
        ordering = ["nutrient_name", "sex", "age_min", "life_stage"]
        constraints = [
            models.UniqueConstraint(
                fields=["nutrient_usda_id", "sex", "age_min", "life_stage"],
                name="one_target_per_group",
            )
        ]

    def __str__(self) -> str:
        ages = f"{self.age_min}-{self.age_max}" if self.age_max else f"{self.age_min}+"
        return f"{self.nutrient_name}, {self.sex} {ages} ({self.life_stage})"
