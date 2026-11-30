"""Controllers for UC3 and UC4. Keep them thin: validate input, call a service, return JSON."""

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.progress.models import GoalType

from . import services
from .serializers import MealSlotSerializer, SurveyResponseSerializer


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


class MealStructureSerializer(serializers.Serializer):
    meal_structure = MealSlotSerializer(many=True)


class MealStructureView(APIView):
    """UC4 meal structure, editable any time from Settings (without retaking the survey)."""

    @extend_schema(responses=dict, summary="Current meal structure (yours or the standard day)")
    def get(self, request):
        return Response(services.meal_structure_info(request.user))

    @extend_schema(
        request=MealStructureSerializer,
        responses=dict,
        summary="Change your meal structure (empty list = standard day)",
    )
    def put(self, request):
        serializer = MealStructureSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.save_meal_structure(request.user, serializer.validated_data["meal_structure"])
        except ValueError as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(services.meal_structure_info(request.user))
