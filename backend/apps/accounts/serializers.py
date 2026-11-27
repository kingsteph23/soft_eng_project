from django.contrib.auth import password_validation
from rest_framework import serializers

from .models import User, validate_timezone


class UserSerializer(serializers.ModelSerializer):
    """The signed-in user, as the frontend sees them."""

    has_completed_survey = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "timezone",
            "planning_mode",
            "date_joined",
            "is_staff",
            "has_completed_survey",
        ]
        read_only_fields = ["id", "email", "planning_mode", "date_joined", "is_staff"]

    def get_has_completed_survey(self, user: User) -> bool:
        return user.survey_responses.exists()

    def validate_timezone(self, value: str) -> str:
        validate_timezone(value)
        return value


class RegisterSerializer(serializers.Serializer):
    """UC1 Register: email and password. The browser also sends its timezone."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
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
        password_validation.validate_password(attrs["password"], User(email=attrs["email"]))
        return attrs

    def create(self, validated_data) -> User:
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    """UC2 Log In."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
