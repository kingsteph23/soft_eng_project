from django.urls import path

from . import views

urlpatterns = [
    path("", views.SurveyView.as_view(), name="survey"),
    path("meal-structure/", views.MealStructureView.as_view(), name="meal-structure"),
]
