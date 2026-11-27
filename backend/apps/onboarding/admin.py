from django.contrib import admin

from .models import SurveyResponse


@admin.register(SurveyResponse)
class SurveyResponseAdmin(admin.ModelAdmin):
    list_display = ["user", "created_at", "planning_mode", "activity_level"]
    list_filter = ["planning_mode", "activity_level"]
    search_fields = ["user__email"]
    readonly_fields = ["created_at"]
