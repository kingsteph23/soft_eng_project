"""Controllers for UC1 Register, UC2 Log In and the user's settings.

Login uses Django sessions: the server sets an HttpOnly session cookie, and every
state-changing request must send the CSRF token (the frontend's API client does this).
"""

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import (
    ChangeEmailSerializer,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    RegisterSerializer,
    UserSerializer,
)


class DeleteAccountView(APIView):
    """Delete the signed-in user's account and all of their data (privacy of health data).

    Everything the user owns is removed by the database's cascading deletes: survey answers,
    goals, weights, progress, meal plans, custom foods and private recipes. Shared data
    (USDA foods, admin recipes) is untouched. This cannot be undone.
    """

    throttle_scope = "auth"

    @extend_schema(request=DeleteAccountSerializer, responses={204: None})
    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["password"]):
            return Response({"detail": "Incorrect password."}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        logout(request)
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CsrfView(APIView):
    """Sets the `csrftoken` cookie. The frontend calls this once when it starts."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(responses={204: None})
    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegisterView(APIView):
    """UC1 Register: creates the account and signs the user in."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """UC2 Log In."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=LoginSerializer, responses={200: UserSerializer})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["email"].lower(),
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response(
                {"detail": "Incorrect email or password."}, status=status.HTTP_400_BAD_REQUEST
            )
        login(request, user)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    """End of session (state diagram: "End of Session")."""

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """The signed-in user. PATCH changes settings (name, timezone)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=UserSerializer, responses=UserSerializer)
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


def _account_call(call):
    try:
        return call()
    except services.AccountError as error:
        detail = error.detail if isinstance(error.detail, dict) else {"detail": error.detail}
        return Response(detail, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    """Settings: change the password (needs the current one). Stays signed in."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    @extend_schema(request=ChangePasswordSerializer, responses={204: None})
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        def change():
            services.change_password(request.user, data["current_password"], data["new_password"])
            # Keep this session signed in; other sessions of this user are signed out.
            update_session_auth_hash(request, request.user)
            return Response(status=status.HTTP_204_NO_CONTENT)

        return _account_call(change)


class ChangeEmailView(APIView):
    """Settings: change the login email (needs the current password)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    @extend_schema(request=ChangeEmailSerializer, responses=UserSerializer)
    def post(self, request):
        serializer = ChangeEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return _account_call(
            lambda: Response(
                UserSerializer(
                    services.change_email(request.user, data["current_password"], data["new_email"])
                ).data
            )
        )


class PasswordResetView(APIView):
    """ "Forgot password?": emails a one-time link. Always answers the same way."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=PasswordResetSerializer, responses={204: None})
    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.send_password_reset(serializer.validated_data["email"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(APIView):
    """Set a new password from the emailed link (uid + token)."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=PasswordResetConfirmSerializer, responses={204: None})
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        def reset():
            services.reset_password(data["uid"], data["token"], data["new_password"])
            return Response(status=status.HTTP_204_NO_CONTENT)

        return _account_call(reset)
