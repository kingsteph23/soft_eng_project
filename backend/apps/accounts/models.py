from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models

from common.weeks import is_valid_timezone


def validate_timezone(value: str) -> None:
    if not is_valid_timezone(value):
        raise ValidationError(f"'{value}' is not a valid IANA timezone, e.g. 'America/New_York'.")


class UserManager(BaseUserManager):
    """Users log in with their email address instead of a username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)  # stored hashed, never in plain text
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        """An administrator: can sign in to the Django admin panel."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """A person using the app. `is_staff=True` makes them an administrator (Django admin)."""

    class PlanningMode(models.TextChoices):
        MANUAL = "manual", "Manual"
        AUTOMATIC = "automatic", "Automatic"

    username = None
    email = models.EmailField("email address", unique=True)
    timezone = models.CharField(
        max_length=64,
        default="America/New_York",
        validators=[validate_timezone],
        help_text="IANA timezone, captured from the browser at registration. "
        "Defines the user's local days and weeks.",
    )
    planning_mode = models.CharField(
        max_length=16,
        choices=PlanningMode.choices,
        default=PlanningMode.MANUAL,
        help_text="UC3. Automatic: weekly plans are generated. Manual: weeks start blank.",
    )
    last_processed_week = models.DateField(
        null=True,
        blank=True,
        help_text="Monday of the last week the weekly update (UC5) finished for this user. "
        "Makes the hourly scheduler safe to run twice.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email
