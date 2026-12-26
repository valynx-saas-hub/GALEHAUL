from django.urls import include, path, re_path

from config.views import serve_spa

urlpatterns = [
    path("api/", include("trips.urls")),
    re_path(r"^(?!api/|static/).*$", serve_spa, name="spa"),
]
