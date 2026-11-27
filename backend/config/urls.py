from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from common.views import health

admin.site.site_header = "Meal Prep administration"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/survey/", include("apps.onboarding.urls")),
    path("api/", include("apps.foods.urls")),
    path("api/", include("apps.mealplans.urls")),
    path("api/", include("apps.progress.urls")),
]

if settings.DEBUG:
    # Interactive API docs: http://localhost:8000/api/docs/ (development only).
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"),
    ]
