from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["email"]
    list_display = ["email", "display_name", "timezone", "planning_mode", "is_staff", "date_joined"]
    list_filter = ["is_staff", "is_superuser", "is_active", "planning_mode"]
    search_fields = ["email", "display_name"]
    readonly_fields = ["date_joined", "last_login", "last_processed_week"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        (
            "Profile",
            {
                "fields": [
                    "display_name",
                    "date_of_birth",
                    "timezone",
                    "unit_system",
                    "planning_mode",
                ]
            },
        ),
        ("Weekly update (UC5)", {"fields": ["last_processed_week"]}),
        (
            "Permissions",
            {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]},
        ),
        ("Dates", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (None, {"classes": ["wide"], "fields": ["email", "password1", "password2"]}),
    ]
