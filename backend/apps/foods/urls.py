from django.urls import path

from . import views

urlpatterns = [
    path("foods/", views.FoodListView.as_view(), name="food-list"),
    path("foods/<int:pk>/", views.FoodDetailView.as_view(), name="food-detail"),
    path("recipes/", views.RecipeListView.as_view(), name="recipe-list"),
    path("recipes/<int:pk>/", views.RecipeDetailView.as_view(), name="recipe-detail"),
    path("ratings/", views.RatingListView.as_view(), name="rating-list"),
    path("allergens/", views.AllergenListView.as_view(), name="allergen-list"),
    path(
        "dietary-restrictions/",
        views.DietaryRestrictionListView.as_view(),
        name="dietary-restriction-list",
    ),
]
