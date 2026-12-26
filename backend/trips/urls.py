from django.urls import path

from trips.api.views import analyze, health, heatmap, suggest

urlpatterns = [
    path("health", health, name="health"),
    path("v1/places/suggest", suggest, name="suggest"),
    path("v1/trips/analyze", analyze, name="analyze"),
    path("v1/trips/heatmap", heatmap, name="heatmap"),
]
