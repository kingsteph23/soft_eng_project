"""Account security: change password, change email, and password reset by email.

Not in the design document; added because a real account needs them (see ARCHITECTURE.md,
"Additions beyond the design document"). Every change needs the current password, except a
reset, which needs a one-time link sent to the account's email.
"""

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import User


class AccountError(ValueError):
    """Shown to the user as a 400 error (message, or field -> messages)."""

    def __init__(self, detail):
        super().__init__(str(detail))
        self.detail = detail


def _check_new_password(user: User, password: str) -> None:
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise AccountError({"new_password": list(error.messages)}) from error


def change_password(user: User, current: str, new: str) -> None:
    if not user.check_password(current):
        raise AccountError({"current_password": ["Incorrect password."]})
    _check_new_password(user, new)
    user.set_password(new)
    user.save(update_fields=["password"])


def change_email(user: User, current_password: str, new_email: str) -> User:
    if not user.check_password(current_password):
        raise AccountError({"current_password": ["Incorrect password."]})
    email = User.objects.normalize_email(new_email).lower()
    if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
        raise AccountError({"new_email": ["An account with this email already exists."]})
    user.email = email
    user.save(update_fields=["email"])
    return user


def send_password_reset(email: str) -> None:
    """Email a one-time reset link, if an active account has this email.

    The response never says whether the email has an account (so the form cannot be used to
    find out who uses the app). The link expires (PASSWORD_RESET_TIMEOUT) and stops working
    once used or once the password changes.
    """
    user = User.objects.filter(email__iexact=email.strip(), is_active=True).first()
    if user is None or not user.has_usable_password():
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
    hours = settings.PASSWORD_RESET_TIMEOUT // 3600
    send_mail(
        subject="Reset your Meal Prep password",
        message=(
            "Someone asked to reset the password of your Meal Prep account.\n\n"
            f"To choose a new password, open this link within {hours} hours:\n{link}\n\n"
            "If it was not you, ignore this email: your password stays the same."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def reset_password(uid: str, token: str, new_password: str) -> User:
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError) as error:
        raise AccountError("This reset link is not valid. Ask for a new one.") from error
    if not default_token_generator.check_token(user, token):
        raise AccountError("This reset link has expired or was already used. Ask for a new one.")
    _check_new_password(user, new_password)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return user
