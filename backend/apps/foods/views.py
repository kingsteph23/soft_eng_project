"""Controllers for the food database and UC8 Save Custom Preset."""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from common.stubs import not_implemented

from .serializers import (
    CustomIngredientSerializer,
    FoodDetailSerializer,
    FoodSerializer,
    MealPresetSerializer,
)


class FoodListView(APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("search", str, description="Part of the food name"),
            OpenApiParameter("source", str, enum=["usda", "custom"]),
        ],
        responses=FoodSerializer(many=True),
        summary="Browse and search the food database",
    )
    def get(self, request):
        """USDA foods plus the user's own custom ingredients. Calls services.search_foods."""
        return not_implemented("Food database search")

    @extend_schema(
        request=CustomIngredientSerializer,
        responses={201: FoodSerializer},
        summary="UC8 Save Custom Preset (ingredient)",
    )
    def post(self, request):
        """Create a custom ingredient. Calls services.create_custom_ingredient."""
        return not_implemented("UC8 Save Custom Preset (ingredient)")


class FoodDetailView(APIView):
    @extend_schema(responses=FoodDetailSerializer, summary="One food with all its nutrients")
    def get(self, request, pk: int):
        return not_implemented("Food details")


class MealPresetListView(APIView):
    @extend_schema(responses=MealPresetSerializer(many=True), summary="The user's custom meals")
    def get(self, request):
        return not_implemented("UC8 Save Custom Preset (list meals)")

    @extend_schema(
        request=MealPresetSerializer,
        responses={201: MealPresetSerializer},
        summary="UC8 Save Custom Preset (meal)",
    )
    def post(self, request):
        """Calls services.save_meal_preset."""
        return not_implemented("UC8 Save Custom Preset (meal)")


class MealPresetDetailView(APIView):
    @extend_schema(responses=MealPresetSerializer)
    def get(self, request, pk: int):
        return not_implemented("UC8 Save Custom Preset (view meal)")

    @extend_schema(request=MealPresetSerializer, responses=MealPresetSerializer)
    def put(self, request, pk: int):
        return not_implemented("UC8 Save Custom Preset (edit meal)")

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        return not_implemented("UC8 Save Custom Preset (delete meal)")
