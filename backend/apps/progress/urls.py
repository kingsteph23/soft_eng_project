from django.urls import path

from . import views

urlpatterns = [
    path("goals/", views.GoalsView.as_view(), name="goals"),
    path("weights/", views.WeightEntryListView.as_view(), name="weight-list"),
    path("calendar/", views.CalendarView.as_view(), name="calendar"),
    path("history/", views.HistoryView.as_view(), name="history"),
]
