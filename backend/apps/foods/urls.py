from django.urls import path

from . import views

urlpatterns = [
    path("foods/", views.FoodListView.as_view(), name="food-list"),
    path("foods/<int:pk>/", views.FoodDetailView.as_view(), name="food-detail"),
    path("meal-presets/", views.MealPresetListView.as_view(), name="meal-preset-list"),
    path("meal-presets/<int:pk>/", views.MealPresetDetailView.as_view(), name="meal-preset-detail"),
]
