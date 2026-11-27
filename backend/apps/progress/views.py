"""Controllers for UC10, UC11, UC12 and UC14. (UC13 has no endpoint: it is triggered by others.)"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from common.stubs import not_implemented

from .serializers import (
    CalendarSerializer,
    GoalSerializer,
    GoalsPageSerializer,
    UpdateGoalsSerializer,
    WeightEntrySerializer,
)


class GoalsView(APIView):
    @extend_schema(responses=GoalsPageSerializer, summary="UC10 View Goals and Progress")
    def get(self, request):
        return not_implemented("UC10 View Goals and Progress")

    @extend_schema(
        request=UpdateGoalsSerializer,
        responses=GoalSerializer(many=True),
        summary="UC12 Update Goals",
    )
    def put(self, request):
        """Calls services.update_goals (which triggers UC13)."""
        return not_implemented("UC12 Update Goals")


class WeightEntryListView(APIView):
    @extend_schema(responses=WeightEntrySerializer(many=True), summary="Weight history")
    def get(self, request):
        return not_implemented("UC14 Record Body Weight (history)")

    @extend_schema(
        request=WeightEntrySerializer,
        responses={201: WeightEntrySerializer},
        summary="UC14 Record Body Weight",
    )
    def post(self, request):
        """Calls services.record_weight (which triggers UC13)."""
        return not_implemented("UC14 Record Body Weight")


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
        return not_implemented("UC11 View Progress Calendar")
