from django.urls import path

from . import views

urlpatterns = [
    path("meal-plans/week/", views.WeekPlanView.as_view(), name="meal-plan-week"),
    path("meal-plans/<int:pk>/", views.MealPlanDetailView.as_view(), name="meal-plan-detail"),
    path(
        "meal-plans/<int:pk>/apply-preset/",
        views.ApplyWeeklyPresetView.as_view(),
        name="meal-plan-apply-preset",
    ),
    path(
        "meal-plans/<int:pk>/generate/",
        views.GenerateWeekView.as_view(),
        name="meal-plan-generate",
    ),
    path(
        "meals/<int:pk>/insert-recipe/",
        views.InsertRecipeView.as_view(),
        name="meal-insert-recipe",
    ),
    path("weekly-presets/", views.WeeklyPresetListView.as_view(), name="weekly-preset-list"),
    path("meal-items/<int:pk>/check/", views.CheckMealItemView.as_view(), name="meal-item-check"),
]
