"""Controllers for UC10, UC11, UC12 and UC14. (UC13 has no endpoint: it is triggered by others.)
Thin: validate input, call a service, return the serializer's output."""

from datetime import date

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import (
    CalendarSerializer,
    GoalSerializer,
    GoalsPageSerializer,
    HistorySerializer,
    UpdateGoalsSerializer,
    WeightEntrySerializer,
)


def _date_param(request, name: str) -> date | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise ValidationError({name: "Use YYYY-MM-DD."}) from error


class GoalsView(APIView):
    @extend_schema(responses=GoalsPageSerializer, summary="UC10 View Goals and Progress")
    def get(self, request):
        return Response(GoalsPageSerializer(services.goals_page(request.user)).data)

    @extend_schema(
        request=UpdateGoalsSerializer,
        responses=GoalSerializer(many=True),
        summary="UC12 Update Goals",
    )
    def put(self, request):
        """Calls services.update_goals (which triggers UC13)."""
        serializer = UpdateGoalsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            goals = services.update_goals(request.user, list(serializer.validated_data["goals"]))
        except ValueError as error:  # health rules (common/health.py)
            raise ValidationError({"detail": str(error)}) from error
        return Response(GoalSerializer(goals, many=True).data)


class HistoryView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter("days", int, description="7 (default) or 30")],
        responses=HistorySerializer,
        summary="Goals over time: calories, protein, vitamins",
    )
    def get(self, request):
        days = 30 if request.query_params.get("days") == "30" else 7
        return Response(HistorySerializer(services.history(request.user, days)).data)


class WeightEntryListView(APIView):
    @extend_schema(responses=WeightEntrySerializer(many=True), summary="Weight history")
    def get(self, request):
        entries = request.user.weight_entries.order_by("-recorded_at")
        return Response(WeightEntrySerializer(entries, many=True).data)

    @extend_schema(
        request=WeightEntrySerializer,
        responses={201: WeightEntrySerializer},
        summary="UC14 Record Body Weight",
    )
    def post(self, request):
        """Calls services.record_weight (which triggers UC13)."""
        serializer = WeightEntrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.record_weight(
            request.user,
            serializer.validated_data["weight_kg"],
            serializer.validated_data.get("recorded_at"),
        )
        return Response(WeightEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class CalendarView(APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("start", str, description="YYYY-MM-DD. Default: account creation."),
            OpenApiParameter("end", str, description="YYYY-MM-DD. Default: today (user's time)."),
        ],
        responses=CalendarSerializer,
        summary="UC11 View Progress Calendar",
    )
    def get(self, request):
        data = services.calendar(
            request.user, _date_param(request, "start"), _date_param(request, "end")
        )
        return Response(CalendarSerializer(data).data)
