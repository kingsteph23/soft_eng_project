"""Controllers for UC6 View Meal Plan, UC7 Edit Meal Plan and UC9 Log Eaten Food."""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from common.stubs import not_implemented

from .serializers import (
    ApplyWeeklyPresetSerializer,
    CheckItemSerializer,
    InsertRecipeSerializer,
    MealItemSerializer,
    MealPlanSerializer,
    SaveWeeklyPresetSerializer,
)


class WeekPlanView(APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter(
                "week_start",
                str,
                description="Monday of the week, YYYY-MM-DD. Default: the user's current week.",
            )
        ],
        responses=MealPlanSerializer,
        summary="UC6 View Meal Plan",
    )
    def get(self, request):
        """The selected week's meals, foods, nutrition, and which foods are checked off."""
        return not_implemented("UC6 View Meal Plan")


class MealPlanDetailView(APIView):
    @extend_schema(request=MealPlanSerializer, responses=MealPlanSerializer, summary="UC7 Edit")
    def put(self, request, pk: int):
        """Replace the plan's meals and items. Calls services.update_plan."""
        return not_implemented("UC7 Edit Meal Plan")


class ApplyWeeklyPresetView(APIView):
    @extend_schema(
        request=ApplyWeeklyPresetSerializer,
        responses=MealPlanSerializer,
        summary="UC7 Insert a saved weekly plan into this week",
    )
    def post(self, request, pk: int):
        return not_implemented("UC7 Edit Meal Plan (insert weekly preset)")


class InsertRecipeView(APIView):
    @extend_schema(
        request=InsertRecipeSerializer,
        responses=MealPlanSerializer,
        summary="UC7 Insert a saved custom meal (recipe) into a meal slot",
    )
    def post(self, request, pk: int):
        """Copies the recipe's ingredients into the meal. Calls services.insert_recipe."""
        return not_implemented("UC7 Edit Meal Plan (insert recipe)")


class WeeklyPresetListView(APIView):
    @extend_schema(responses=MealPlanSerializer(many=True), summary="Saved weekly presets")
    def get(self, request):
        return not_implemented("Weekly presets (list)")

    @extend_schema(
        request=SaveWeeklyPresetSerializer,
        responses={201: MealPlanSerializer},
        summary="Save a week as a weekly preset",
    )
    def post(self, request):
        return not_implemented("Weekly presets (save)")


class CheckMealItemView(APIView):
    @extend_schema(
        request=CheckItemSerializer, responses=MealItemSerializer, summary="UC9 Log Eaten Food"
    )
    def post(self, request, pk: int):
        """Check or uncheck one food. Calls services.set_item_checked (which triggers UC13)."""
        return not_implemented("UC9 Log Eaten Food")
