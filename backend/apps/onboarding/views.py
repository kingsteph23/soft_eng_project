"""Controllers for UC3 and UC4. Keep them thin: validate input, call a service, return JSON."""

from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from common.stubs import not_implemented

from .serializers import SurveyResponseSerializer


class SurveyView(APIView):
    @extend_schema(responses=SurveyResponseSerializer, summary="Current survey answers")
    def get(self, request):
        """The user's most recent survey answers (404 if they have never taken it)."""
        return not_implemented("UC4 Take Dietary Survey (view current answers)")

    @extend_schema(
        request=SurveyResponseSerializer,
        responses={201: SurveyResponseSerializer},
        summary="UC4 Take Dietary Survey (includes UC3 Select Planning Mode)",
    )
    def post(self, request):
        """Submit or retake the survey. Calls services.submit_survey."""
        return not_implemented("UC4 Take Dietary Survey")
