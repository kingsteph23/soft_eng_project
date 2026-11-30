from django.contrib.auth import password_validation
from rest_framework import serializers

from common.health import MINIMUM_AGE, is_adult
from common.weeks import local_today

from .models import User, validate_timezone


class UserSerializer(serializers.ModelSerializer):
    """The signed-in user, as the frontend sees them."""

    has_completed_survey = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "display_name",
            "date_of_birth",
            "timezone",
            "unit_system",
            "planning_mode",
            "date_joined",
            "is_staff",
            "has_completed_survey",
        ]
        # date_of_birth is fixed at registration (it is the age gate).
        read_only_fields = [
            "id",
            "email",
            "date_of_birth",
            "planning_mode",
            "date_joined",
            "is_staff",
        ]

    def get_has_completed_survey(self, user: User) -> bool:
        return user.survey_responses.exists()

    def validate_display_name(self, value: str) -> str:
        return value.strip()

    def validate_timezone(self, value: str) -> str:
        validate_timezone(value)
        return value


class RegisterSerializer(serializers.Serializer):
    """UC1 Register: email, password and date of birth (18+ only). The browser also sends its
    timezone."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    date_of_birth = serializers.DateField()
    timezone = serializers.CharField(required=False, default="America/New_York")

    def validate_email(self, value: str) -> str:
        value = User.objects.normalize_email(value).lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_timezone(self, value: str) -> str:
        validate_timezone(value)
        return value

    def validate(self, attrs):
        today = local_today(attrs.get("timezone", "America/New_York"))
        if attrs["date_of_birth"] > today:
            raise serializers.ValidationError({"date_of_birth": "Enter a real date of birth."})
        if not is_adult(attrs["date_of_birth"], today):
            raise serializers.ValidationError(
                {"date_of_birth": f"You must be {MINIMUM_AGE} or older to use this app."}
            )
        password_validation.validate_password(attrs["password"], User(email=attrs["email"]))
        return attrs

    def create(self, validated_data) -> User:
        return User.objects.create_user(**validated_data)


class DeleteAccountSerializer(serializers.Serializer):
    """Re-enter the password to confirm. Deletes the account and ALL of the user's data."""

    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class LoginSerializer(serializers.Serializer):
    """UC2 Log In."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)


class ChangeEmailSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_email = serializers.EmailField()


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)
