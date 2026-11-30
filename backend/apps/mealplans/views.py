"""Controllers for UC6 View Meal Plan, UC7 Edit Meal Plan and UC9 Log Eaten Food.
Thin: validate input, call a service, return the serializer's output."""

from datetime import date

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from common.weeks import local_today, week_start_of

from . import services
from .models import MealItem, MealPlan
from .serializers import (
    ApplyWeeklyPresetSerializer,
    CheckItemSerializer,
    InsertRecipeSerializer,
    MealItemSerializer,
    MealPlanSerializer,
    SaveWeeklyPresetSerializer,
)


def _plan_response(plan: MealPlan, code=status.HTTP_200_OK) -> Response:
    return Response(MealPlanSerializer(services.reload(plan)).data, status=code)


def _own_plan(request, pk: int, *, preset: bool | None = None) -> MealPlan:
    plans = MealPlan.objects.filter(user=request.user)
    if preset is not None:
        plans = plans.filter(is_preset=preset)
    plan = plans.filter(pk=pk).first()
    if plan is None:
        raise NotFound("Meal plan not found.")
    return plan


def _service(call):
    """Run a service and turn its PlanError into a 400 response with the message."""
    try:
        return call()
    except services.PlanError as error:
        raise ValidationError({"detail": str(error)}) from error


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
        raw = request.query_params.get("week_start")
        try:
            week_start = date.fromisoformat(raw) if raw else None
        except ValueError as error:
            raise ValidationError({"week_start": "Use YYYY-MM-DD."}) from error
        week_start = week_start_of(week_start or local_today(request.user.timezone))
        return _plan_response(services.get_or_create_week_plan(request.user, week_start))


class MealPlanDetailView(APIView):
    @extend_schema(request=MealPlanSerializer, responses=MealPlanSerializer, summary="UC7 Edit")
    def put(self, request, pk: int):
        """Replace the plan's meals and items. Calls services.update_plan."""
        plan = _own_plan(request, pk)
        serializer = MealPlanSerializer(plan, data=request.data)
        serializer.is_valid(raise_exception=True)
        _service(lambda: services.update_plan(request.user, plan, serializer.validated_data))
        return _plan_response(plan)


class ApplyWeeklyPresetView(APIView):
    @extend_schema(
        request=ApplyWeeklyPresetSerializer,
        responses=MealPlanSerializer,
        summary="UC7 Insert a saved weekly plan into this week",
    )
    def post(self, request, pk: int):
        plan = _own_plan(request, pk, preset=False)
        serializer = ApplyWeeklyPresetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        preset = _own_plan(request, serializer.validated_data["weekly_preset_id"], preset=True)
        _service(lambda: services.apply_weekly_preset(request.user, plan, preset))
        return _plan_response(plan)


class GenerateWeekView(APIView):
    @extend_schema(
        request=None,
        responses=MealPlanSerializer,
        summary="New Plan: generate this week automatically",
    )
    def post(self, request, pk: int):
        """Fills the week from the user's goals and preferences (the same generator as automatic
        mode). Days where food is already checked off are kept."""
        plan = _own_plan(request, pk, preset=False)
        if not request.user.survey_responses.exists():
            raise ValidationError({"detail": "Take the dietary survey first."})
        services.generate_week(request.user, plan.week_start)
        return _plan_response(plan)


class InsertRecipeView(APIView):
    @extend_schema(
        request=InsertRecipeSerializer,
        responses=MealPlanSerializer,
        summary="UC7 Insert a saved custom meal (recipe) into a meal slot",
    )
    def post(self, request, pk: int):
        """Copies the recipe's ingredients into the meal. Calls services.insert_recipe."""
        serializer = InsertRecipeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        plan = _service(
            lambda: services.insert_recipe(request.user, pk, data["recipe_id"], data["servings"])
        )
        return _plan_response(plan)


class WeeklyPresetListView(APIView):
    @extend_schema(responses=MealPlanSerializer(many=True), summary="Saved weekly presets")
    def get(self, request):
        presets = services.plan_queryset().filter(user=request.user, is_preset=True)
        return Response(MealPlanSerializer(presets.order_by("name"), many=True).data)

    @extend_schema(
        request=SaveWeeklyPresetSerializer,
        responses={201: MealPlanSerializer},
        summary="Save a week as a weekly preset",
    )
    def post(self, request):
        serializer = SaveWeeklyPresetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = _own_plan(request, serializer.validated_data["plan_id"])
        preset = _service(
            lambda: services.save_weekly_preset(
                request.user, plan, serializer.validated_data["name"]
            )
        )
        return _plan_response(preset, status.HTTP_201_CREATED)


class CheckMealItemView(APIView):
    @extend_schema(
        request=CheckItemSerializer, responses=MealItemSerializer, summary="UC9 Log Eaten Food"
    )
    def post(self, request, pk: int):
        """Check or uncheck one food. Calls services.set_item_checked (which triggers UC13)."""
        item = (
            MealItem.objects.select_related("meal__plan", "food")
            .filter(pk=pk, meal__plan__user=request.user)
            .first()
        )
        if item is None:
            raise NotFound("Meal item not found.")
        serializer = CheckItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = _service(
            lambda: services.set_item_checked(
                request.user, item, serializer.validated_data["checked"]
            )
        )
        return Response(MealItemSerializer(item).data)
