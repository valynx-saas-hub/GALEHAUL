from django.conf import settings
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.request import Request
from rest_framework.response import Response

from trips.api.serializers import AnalyzeSerializer, HeatmapSerializer, SuggestSerializer
from trips.api.throttles import (
    AnalyzeThrottle,
    HealthThrottle,
    HeatmapThrottle,
    SuggestThrottle,
)
from trips.services.analyze import analyze_trip
from trips.services.errors import AppError
from trips.services.geocoding import suggest_places
from trips.services.heatmap import build_heatmap


@api_view(["GET"])
@throttle_classes([HealthThrottle])
def health(_request: Request) -> Response:
    return Response(
        {
            "status": "ok",
            "routing_configured": bool(settings.MAPBOX_TOKEN),
        }
    )


@api_view(["GET"])
@throttle_classes([SuggestThrottle])
def suggest(request: Request) -> Response:
    serializer = SuggestSerializer(data=request.query_params)
    if not serializer.is_valid():
        return _validation_error(serializer)

    try:
        places = suggest_places(
            serializer.validated_data["q"],
            country=serializer.validated_data.get("country") or None,
        )
    except AppError as exc:
        return Response(exc.as_dict(), status=exc.status)

    return Response({"places": places})


@api_view(["POST"])
@throttle_classes([AnalyzeThrottle])
def analyze(request: Request) -> Response:
    serializer = AnalyzeSerializer(data=request.data)
    if not serializer.is_valid():
        return _validation_error(serializer)

    try:
        body, cache_hit = analyze_trip(serializer.validated_data)
    except AppError as exc:
        response = Response(exc.as_dict(), status=exc.status)
        if exc.retry_after:
            response["Retry-After"] = str(exc.retry_after)
        return response
    except Exception:
        return Response(
            {
                "error": {
                    "code": "analysis_failed",
                    "message": "The analysis failed unexpectedly. Retry the same trip.",
                }
            },
            status=503,
        )

    response = Response(body, status=200)
    response["X-Request-Id"] = body["request_id"]
    response["X-Cache"] = "HIT" if cache_hit else "MISS"
    return response


@api_view(["POST"])
@throttle_classes([HeatmapThrottle])
def heatmap(request: Request) -> Response:
    serializer = HeatmapSerializer(data=request.data)
    if not serializer.is_valid():
        return _validation_error(serializer)

    try:
        body, cache_hit = build_heatmap(serializer.validated_data)
    except AppError as exc:
        response = Response(exc.as_dict(), status=exc.status)
        if exc.retry_after:
            response["Retry-After"] = str(exc.retry_after)
        return response
    except Exception:
        return Response(
            {
                "error": {
                    "code": "heatmap_failed",
                    "message": "The corridor heatmap failed unexpectedly. Retry in a moment.",
                }
            },
            status=503,
        )

    response = Response(body, status=200)
    response["X-Request-Id"] = body["request_id"]
    response["X-Cache"] = "HIT" if cache_hit else "MISS"
    return response


def _validation_error(serializer) -> Response:
    field = next(iter(serializer.errors))
    message = serializer.errors[field]
    if isinstance(message, list):
        message = message[0]
    return Response(
        {
            "error": {
                "code": "validation_error",
                "message": str(message),
                "field": field,
            }
        },
        status=400,
    )
