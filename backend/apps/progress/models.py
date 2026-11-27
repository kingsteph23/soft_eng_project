from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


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
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-is_active", "horizon", "goal_type", "-created_at"]

    def __str__(self) -> str:
        return f"{self.user}: {self.get_goal_type_display()} ({self.get_horizon_display()})"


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


class ProgressSnapshot(models.Model):
    """UC13 output: the latest progress value for one goal, as shown on the goals page."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="progress_snapshots"
    )
    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="snapshots")
    value = models.DecimalField(max_digits=9, decimal_places=2, help_text="Current value.")
    percent_complete = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, help_text="0-100, when it applies."
    )
    computed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-computed_at"]
        get_latest_by = "computed_at"

    def __str__(self) -> str:
        return f"{self.goal}: {self.value} at {self.computed_at:%Y-%m-%d %H:%M}"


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
