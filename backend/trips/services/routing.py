from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

from django.conf import settings

from trips.domain.units import meters_to_miles
from trips.services.cache import ROUTE_CACHE, ROUTE_TTL
from trips.services.errors import AppError
from trips.services.geocoding import Place
from trips.services.http import get_json

MAX_DRIVING_MILES = 6213.7  # Mapbox driving profile limit is 10,000 km.


@dataclass(frozen=True)
class RouteOption:
    route_id: str
    label: str
    distance_miles: float
    duration_minutes: float
    coordinates: list[list[float]]


def fetch_routes(origin: Place, destination: Place) -> list[RouteOption]:
    token = settings.MAPBOX_TOKEN
    if not token:
        raise AppError(
            "routing_unconfigured",
            "Mapbox is not configured on the server.",
            status=503,
        )

    cache_key = (
        "routes:v2-noro-ferry:"
        f"{origin.lon:.4f},{origin.lat:.4f}:"
        f"{destination.lon:.4f},{destination.lat:.4f}"
    )
    cached = ROUTE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    coords = f"{origin.lon},{origin.lat};{destination.lon},{destination.lat}"
    url = (
        "https://api.mapbox.com/directions/v5/mapbox/driving/"
        f"{coords}?alternatives=true&geometries=geojson&overview=full"
        "&steps=true&exclude=ferry&notifications=all"
        f"&access_token={quote(token)}"
    )
    try:
        payload = get_json(url)
    except AppError as exc:
        raise _wrap_routing_error(exc) from exc

    if not isinstance(payload, dict):
        raise AppError(
            "routing_failed",
            "The routing provider returned an unreadable response.",
            status=503,
        )

    code = payload.get("code")
    if code == "NoSegment":
        raise AppError(
            "no_route",
            "One of those places is not on a drivable road. Pick a nearby city or address.",
            status=422,
        )
    if code == "NoRoute":
        raise AppError(
            "no_route",
            "No driving route exists between those places. Ocean crossings and intercontinental trips are not supported.",
            status=422,
        )
    if code not in {None, "Ok"}:
        raise AppError(
            "no_route",
            "No driving route was found between those places.",
            status=422,
        )

    raw_routes = payload.get("routes") or []
    if not raw_routes:
        raise AppError(
            "no_route",
            "No driving route was found between those places.",
            status=422,
        )

    routes: list[RouteOption] = []
    for index, raw in enumerate(raw_routes[:3]):
        if not isinstance(raw, dict):
            continue
        if _route_requires_ferry(raw):
            continue
        geometry = raw.get("geometry") or {}
        coordinates = geometry.get("coordinates") or []
        cleaned = _clean_coordinates(coordinates)
        if len(cleaned) < 2:
            continue
        try:
            distance_miles = meters_to_miles(float(raw.get("distance") or 0))
            duration_minutes = float(raw.get("duration") or 0) / 60.0
        except (TypeError, ValueError):
            continue
        if distance_miles <= 0 or duration_minutes <= 0:
            continue
        if distance_miles > MAX_DRIVING_MILES:
            raise AppError(
                "no_route",
                "That trip is longer than the routing provider allows for a driving route.",
                status=422,
            )
        routes.append(
            RouteOption(
                route_id=f"route_{len(routes) + 1}",
                label=f"Route {chr(65 + len(routes))}",
                distance_miles=distance_miles,
                duration_minutes=duration_minutes,
                coordinates=cleaned,
            )
        )

    if not routes:
        raise AppError(
            "no_route",
            "No overland truck route exists between those places. "
            "Ocean crossings and ferry-only paths are not supported.",
            status=422,
        )

    ROUTE_CACHE.set(cache_key, routes, ttl_seconds=ROUTE_TTL)
    return routes


def _route_requires_ferry(raw_route: dict) -> bool:
    """Mapbox exclude=ferry is best-effort; reject routes that still include ferry legs."""
    for leg in raw_route.get("legs") or []:
        if not isinstance(leg, dict):
            continue
        for note in leg.get("notifications") or []:
            if not isinstance(note, dict):
                continue
            if note.get("type") != "violation":
                continue
            subtype = str(note.get("subtype") or "").lower()
            if "ferry" in subtype:
                return True
        for step in leg.get("steps") or []:
            if not isinstance(step, dict):
                continue
            if str(step.get("mode") or "").lower() == "ferry":
                return True
    return False


def _clean_coordinates(raw: object) -> list[list[float]]:
    if not isinstance(raw, list):
        return []
    cleaned: list[list[float]] = []
    for point in raw:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        try:
            lon = float(point[0])
            lat = float(point[1])
        except (TypeError, ValueError):
            continue
        if -180 <= lon <= 180 and -90 <= lat <= 90:
            cleaned.append([lon, lat])
    return cleaned


def _wrap_routing_error(exc: AppError) -> AppError:
    if exc.code == "upstream_rate_limited":
        return AppError(
            "routing_failed",
            "The routing provider is rate limiting requests. Try again shortly.",
            status=503,
            retry_after=exc.retry_after,
        )
    if exc.upstream_status == 422 or exc.upstream_code == "InvalidInput":
        return AppError(
            "no_route",
            "Those places cannot be routed as a driving trip.",
            status=422,
        )
    if exc.code in {"upstream_failed", "upstream_auth"}:
        return AppError(
            "routing_failed",
            "Driving routes are unavailable right now. Retry in a moment.",
            status=503,
            retry_after=exc.retry_after or 15,
        )
    return exc
