"""Controllers for UC3 and UC4. Keep them thin: validate input, call a service, return JSON."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.progress.models import GoalType

from . import services
from .serializers import SurveyResponseSerializer


class SurveyView(APIView):
    @extend_schema(responses=SurveyResponseSerializer, summary="Current survey answers")
    def get(self, request):
        """The user's most recent survey answers (404 if they have never taken it).
        Also returns the current weight goal, so a retake can start from the old answers."""
        survey = request.user.survey_responses.order_by("-created_at").first()
        if survey is None:
            raise NotFound("You have not taken the survey yet.")
        data = SurveyResponseSerializer(survey, context={"request": request}).data
        goal = request.user.goals.filter(is_active=True, goal_type=GoalType.WEIGHT_CHANGE).first()
        data["weight_direction"] = goal.direction if goal else "maintain"
        data["weekly_rate_kg"] = str(goal.weekly_rate_kg) if goal and goal.weekly_rate_kg else None
        return Response(data)

    @extend_schema(
        request=SurveyResponseSerializer,
        responses={201: SurveyResponseSerializer},
        summary="UC4 Take Dietary Survey (includes UC3 Select Planning Mode)",
    )
    def post(self, request):
        """Submit or retake the survey. Calls services.submit_survey."""
        serializer = SurveyResponseSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        survey = services.submit_survey(request.user, serializer.validated_data)
        return Response(
            SurveyResponseSerializer(survey, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
