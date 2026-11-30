"""Controllers for the food database, recipes (UC8) and the survey's reference lists.
Thin: validate input, call a service, return the serializer's output."""

from django.db.models import Prefetch
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Allergen, DietaryRestriction, Food, Recipe, RecipeIngredient
from .serializers import (
    AllergenSerializer,
    CustomFoodSerializer,
    DietaryRestrictionSerializer,
    FoodDetailSerializer,
    FoodSerializer,
    RatingSerializer,
    RecipeSerializer,
)

SEARCH_LIMIT = 25


def _service(call):
    """Run a service and turn its FoodError into a 400 response with the message."""
    try:
        return call()
    except services.FoodError as error:
        raise ValidationError({"detail": str(error)}) from error


def _own_custom_food(request, pk: int) -> Food:
    food = Food.objects.filter(pk=pk, source=Food.Source.CUSTOM, owner=request.user).first()
    if food is None:
        raise NotFound("Custom food not found.")
    return food


def _recipes(request):
    lines = (
        RecipeIngredient.objects.select_related("food")
        .prefetch_related("food__portions")
        .order_by("position", "id")
    )
    return services.recipes_visible_to(request.user, include_archived=True).prefetch_related(
        Prefetch("ingredients", queryset=lines)
    )


class FoodListView(APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("search", str, description="Words in the food name"),
            OpenApiParameter("source", str, enum=["usda", "custom"]),
        ],
        responses=FoodSerializer(many=True),
        summary="Browse and search the food database",
    )
    def get(self, request):
        """USDA foods plus the user's own custom foods, best matches first (at most 25)."""
        query = request.query_params.get("search", "").strip()
        source = request.query_params.get("source")
        groups = services.search_foods(request.user, query, SEARCH_LIMIT, source)
        results = []
        for food, others in groups:
            row = FoodSerializer(food).data
            # Other versions of the same food, each with its own nutrition (never merged).
            row["other_versions"] = FoodSerializer(others, many=True).data
            results.append(row)
        return Response(
            {
                "count": services.count_matches(request.user, query, source),
                "next": None,
                "previous": None,
                "results": results,
            }
        )

    @extend_schema(
        request=CustomFoodSerializer,
        responses={201: CustomFoodSerializer},
        summary="UC8 Save Custom Preset (ingredient)",
    )
    def post(self, request):
        """Create a custom food. Calls services.create_custom_food."""
        serializer = CustomFoodSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        food = _service(
            lambda: services.create_custom_food(request.user, dict(serializer.validated_data))
        )
        return Response(CustomFoodSerializer(food).data, status=status.HTTP_201_CREATED)


class FoodDetailView(APIView):
    @extend_schema(
        responses=FoodDetailSerializer,
        summary="One food with its portions, ingredients and all nutrients",
    )
    def get(self, request, pk: int):
        food = services.get_visible_food(request.user, pk)
        if food is None:
            raise NotFound("Food not found.")
        return Response(FoodDetailSerializer(food).data)

    @extend_schema(
        request=CustomFoodSerializer,
        responses=CustomFoodSerializer,
        summary="Edit one of your custom foods (new version if its nutrition changes after use)",
    )
    def put(self, request, pk: int):
        """Calls services.update_custom_food."""
        food = _own_custom_food(request, pk)
        serializer = CustomFoodSerializer(food, data=request.data)
        serializer.is_valid(raise_exception=True)
        food = _service(
            lambda: services.update_custom_food(request.user, food, dict(serializer.validated_data))
        )
        return Response(CustomFoodSerializer(food).data)

    @extend_schema(responses={204: None}, summary="Archive one of your custom foods")
    def delete(self, request, pk: int):
        """Archives (hides) instead of deleting. Calls services.archive_custom_food."""
        food = _own_custom_food(request, pk)
        _service(lambda: services.archive_custom_food(request.user, food))
        return Response(status=status.HTTP_204_NO_CONTENT)


class RecipeListView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter("search", str, description="Part of the recipe name")],
        responses=RecipeSerializer(many=True),
        summary="Recipe Database: shared recipes plus your own",
    )
    def get(self, request):
        recipes = _recipes(request).filter(is_archived=False)
        for word in request.query_params.get("search", "").split()[:8]:
            recipes = recipes.filter(name__icontains=word)
        return Response(RecipeSerializer(recipes[:100], many=True).data)

    @extend_schema(
        request=RecipeSerializer,
        responses={201: RecipeSerializer},
        summary="UC8 Save Custom Preset (meal / recipe)",
    )
    def post(self, request):
        """Calls services.save_recipe."""
        serializer = RecipeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipe = _service(
            lambda: services.save_recipe(request.user, dict(serializer.validated_data))
        )
        return Response(
            RecipeSerializer(_recipes(request).get(pk=recipe.pk)).data,
            status=status.HTTP_201_CREATED,
        )


class RecipeDetailView(APIView):
    def _get(self, request, pk: int) -> Recipe:
        recipe = _recipes(request).filter(pk=pk).first()
        if recipe is None:
            raise NotFound("Recipe not found.")
        return recipe

    @extend_schema(responses=RecipeSerializer)
    def get(self, request, pk: int):
        return Response(RecipeSerializer(self._get(request, pk)).data)

    @extend_schema(request=RecipeSerializer, responses=RecipeSerializer)
    def put(self, request, pk: int):
        """Only your own recipes. Calls services.save_recipe."""
        recipe = self._get(request, pk)
        serializer = RecipeSerializer(recipe, data=request.data)
        serializer.is_valid(raise_exception=True)
        _service(
            lambda: services.save_recipe(request.user, dict(serializer.validated_data), recipe)
        )
        return Response(RecipeSerializer(self._get(request, pk)).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        """Archives your own recipe. Calls services.archive_recipe."""
        recipe = self._get(request, pk)
        _service(lambda: services.archive_recipe(request.user, recipe))
        return Response(status=status.HTTP_204_NO_CONTENT)


class RatingListView(APIView):
    """Your star ratings; automatic plans learn your taste from them."""

    @extend_schema(responses=RatingSerializer(many=True), summary="Your ratings")
    def get(self, request):
        rows = request.user.ratings.values("food_id", "recipe_id", "stars")
        return Response(RatingSerializer(rows, many=True).data)

    @extend_schema(
        request=RatingSerializer, responses=RatingSerializer, summary="Rate a food or recipe"
    )
    def put(self, request):
        serializer = RatingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        _service(
            lambda: services.rate(
                request.user, data.get("stars"), data.get("food_id"), data.get("recipe_id")
            )
        )
        return Response(serializer.data)


@extend_schema(summary="Allergens to choose from in the survey (UC4)")
class AllergenListView(ListAPIView):
    """A fixed reference list, maintained by administrators."""

    queryset = Allergen.objects.all()
    serializer_class = AllergenSerializer
    pagination_class = None


@extend_schema(summary="Dietary restrictions to choose from in the survey (UC4)")
class DietaryRestrictionListView(ListAPIView):
    """A fixed reference list, maintained by administrators."""

    queryset = DietaryRestriction.objects.all()
    serializer_class = DietaryRestrictionSerializer
    pagination_class = None
