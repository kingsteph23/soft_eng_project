"""Controllers for the food database, recipes (UC8) and the survey's reference lists."""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.generics import ListAPIView
from rest_framework.views import APIView

from common.stubs import not_implemented

from .models import Allergen, DietaryRestriction
from .serializers import (
    AllergenSerializer,
    CustomFoodSerializer,
    DietaryRestrictionSerializer,
    FoodDetailSerializer,
    FoodSerializer,
    RecipeSerializer,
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
        """USDA foods plus the user's own custom foods. Calls services.search_foods."""
        return not_implemented("Food database search")

    @extend_schema(
        request=CustomFoodSerializer,
        responses={201: CustomFoodSerializer},
        summary="UC8 Save Custom Preset (ingredient)",
    )
    def post(self, request):
        """Create a custom food. Calls services.create_custom_food."""
        return not_implemented("UC8 Save Custom Preset (ingredient)")


class FoodDetailView(APIView):
    @extend_schema(
        responses=FoodDetailSerializer,
        summary="One food with its portions, ingredients and all nutrients",
    )
    def get(self, request, pk: int):
        return not_implemented("Food details")

    @extend_schema(
        request=CustomFoodSerializer,
        responses=CustomFoodSerializer,
        summary="Edit one of your custom foods (new version if its nutrition changes after use)",
    )
    def put(self, request, pk: int):
        """Calls services.update_custom_food."""
        return not_implemented("Edit custom food")

    @extend_schema(responses={204: None}, summary="Archive one of your custom foods")
    def delete(self, request, pk: int):
        """Archives (hides) instead of deleting. Calls services.archive_custom_food."""
        return not_implemented("Archive custom food")


class RecipeListView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter("search", str, description="Part of the recipe name")],
        responses=RecipeSerializer(many=True),
        summary="Recipe Database: shared recipes plus your own",
    )
    def get(self, request):
        return not_implemented("Recipe Database (browse)")

    @extend_schema(
        request=RecipeSerializer,
        responses={201: RecipeSerializer},
        summary="UC8 Save Custom Preset (meal / recipe)",
    )
    def post(self, request):
        """Calls services.save_recipe."""
        return not_implemented("UC8 Save Custom Preset (meal)")


class RecipeDetailView(APIView):
    @extend_schema(responses=RecipeSerializer)
    def get(self, request, pk: int):
        return not_implemented("Recipe details")

    @extend_schema(request=RecipeSerializer, responses=RecipeSerializer)
    def put(self, request, pk: int):
        """Only your own recipes. Calls services.save_recipe."""
        return not_implemented("UC8 Save Custom Preset (edit meal)")

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        """Archives your own recipe. Calls services.archive_recipe."""
        return not_implemented("Archive recipe")


@extend_schema(summary="Allergens to choose from in the survey (UC4)")
class AllergenListView(ListAPIView):
    """Implemented: a fixed reference list, maintained by administrators."""

    queryset = Allergen.objects.all()
    serializer_class = AllergenSerializer
    pagination_class = None


@extend_schema(summary="Dietary restrictions to choose from in the survey (UC4)")
class DietaryRestrictionListView(ListAPIView):
    """Implemented: a fixed reference list, maintained by administrators."""

    queryset = DietaryRestriction.objects.all()
    serializer_class = DietaryRestrictionSerializer
    pagination_class = None
