from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlencode

from django.conf import settings

from trips.services.cache import GEOCODE_CACHE, GEOCODE_TTL
from trips.services.errors import AppError
from trips.services.http import get_json

# Mapbox Geocoding v5 types. Country and region are too coarse to start a truck route.
# POI search is not available on Geocoding v5; cities, addresses, and postcodes are.
ROUTABLE_TYPES = "postcode,district,place,locality,neighborhood,address"
COARSE_TYPES = frozenset({"country", "region"})
# Lower number wins when Mapbox ties relevance across feature types (e.g. city vs Buffalo Avenue).
ANALYZE_TYPE_PRIORITY = {
    "place": 0,
    "locality": 1,
    "district": 2,
    "postcode": 3,
    "neighborhood": 4,
    "address": 5,
}
MIN_ANALYZE_RELEVANCE = 0.7
MIN_SUGGEST_RELEVANCE = 0.55


@dataclass(frozen=True)
class Place:
    query: str
    label: str
    lat: float
    lon: float


def _normalize(query: str) -> str:
    return " ".join(query.split()).lower()


def _normalize_country(country: str | None) -> str | None:
    if not country:
        return None
    value = country.strip().lower()
    return value or None


def geocode(query: str, *, field: str, country: str | None = None) -> Place:
    token = settings.MAPBOX_TOKEN
    if not token:
        raise AppError(
            "routing_unconfigured",
            "Mapbox is not configured on the server.",
            status=503,
        )

    country_code = _normalize_country(country)
    cache_key = f"geocode:v3:{_normalize(query)}:{country_code or '*'}"
    cached = GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    try:
        features = _fetch_features(
            query,
            country=country_code,
            autocomplete=False,
            limit=5,
        )
    except AppError as exc:
        raise _wrap_geocode_error(exc) from exc

    feature = _best_routable_for_analyze(features, min_relevance=MIN_ANALYZE_RELEVANCE)
    if feature is None:
        raise AppError(
            "geocode_failed",
            f"Could not find a routable {field}. Try a city, address, or postal code.",
            status=422,
            field=field,
        )

    lon, lat = _center(feature)
    place = Place(
        query=query,
        label=str(feature.get("place_name") or query),
        lat=lat,
        lon=lon,
    )
    GEOCODE_CACHE.set(cache_key, place, ttl_seconds=GEOCODE_TTL)
    return place


def suggest_places(query: str, *, country: str | None = None) -> list[dict]:
    token = settings.MAPBOX_TOKEN
    if not token:
        raise AppError(
            "routing_unconfigured",
            "Mapbox is not configured on the server.",
            status=503,
        )

    country_code = _normalize_country(country)
    try:
        features = _fetch_features(
            query,
            country=country_code,
            autocomplete=True,
            limit=5,
        )
    except AppError as exc:
        raise _wrap_geocode_error(exc) from exc

    suggestions = []
    for feature in features:
        if not _is_routable(feature, min_relevance=MIN_SUGGEST_RELEVANCE):
            continue
        try:
            lon, lat = _center(feature)
        except AppError:
            continue
        suggestions.append(
            {
                "label": str(feature.get("place_name") or query),
                "lat": lat,
                "lon": lon,
            }
        )
    return suggestions


def _fetch_features(
    query: str,
    *,
    country: str | None,
    autocomplete: bool,
    limit: int,
) -> list[dict]:
    params = {
        "access_token": settings.MAPBOX_TOKEN,
        "limit": str(limit),
        "autocomplete": "true" if autocomplete else "false",
        "language": "en",
        "types": ROUTABLE_TYPES,
        "fuzzyMatch": "true",
    }
    if country:
        params["country"] = country
    url = (
        "https://api.mapbox.com/geocoding/v5/mapbox.places/"
        f"{quote(query)}.json?{urlencode(params)}"
    )
    payload = get_json(url)
    features = payload.get("features") if isinstance(payload, dict) else None
    if not isinstance(features, list):
        return []
    return [feature for feature in features if isinstance(feature, dict)]


def _best_routable_for_analyze(features: list[dict], *, min_relevance: float) -> dict | None:
    best: dict | None = None
    best_relevance = -1.0
    best_type_rank = 999
    best_index = len(features)

    for index, feature in enumerate(features):
        if not _is_routable(feature, min_relevance=min_relevance):
            continue
        relevance = feature.get("relevance")
        relevance_value = float(relevance) if isinstance(relevance, (int, float)) else 0.0
        type_rank = _analyze_type_rank(feature)

        if relevance_value > best_relevance + 1e-9:
            best = feature
            best_relevance = relevance_value
            best_type_rank = type_rank
            best_index = index
            continue

        if abs(relevance_value - best_relevance) <= 1e-9 and (
            type_rank < best_type_rank
            or (type_rank == best_type_rank and index < best_index)
        ):
            best = feature
            best_type_rank = type_rank
            best_index = index

    return best


def _analyze_type_rank(feature: dict) -> int:
    place_types = feature.get("place_type") or []
    if isinstance(place_types, list) and place_types:
        primary = str(place_types[0])
        return ANALYZE_TYPE_PRIORITY.get(primary, 99)
    return 99


def _is_routable(feature: dict, *, min_relevance: float) -> bool:
    relevance = feature.get("relevance")
    if isinstance(relevance, (int, float)) and float(relevance) < min_relevance:
        return False
    place_types = feature.get("place_type") or []
    if isinstance(place_types, list) and place_types:
        types = {str(item) for item in place_types}
        if types and types.issubset(COARSE_TYPES):
            return False
    try:
        _center(feature)
    except AppError:
        return False
    return True


def _center(feature: dict) -> tuple[float, float]:
    center = feature.get("center") or []
    if not isinstance(center, (list, tuple)) or len(center) < 2:
        raise AppError(
            "geocode_failed",
            "The geocoder returned a place without coordinates.",
            status=422,
        )
    try:
        lon = float(center[0])
        lat = float(center[1])
    except (TypeError, ValueError) as exc:
        raise AppError(
            "geocode_failed",
            "The geocoder returned a place without coordinates.",
            status=422,
        ) from exc
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise AppError(
            "geocode_failed",
            "The geocoder returned coordinates outside the valid range.",
            status=422,
        )
    return lon, lat


def _wrap_geocode_error(exc: AppError) -> AppError:
    if exc.code == "upstream_rate_limited":
        return exc
    if exc.code in {"upstream_failed", "upstream_auth"}:
        return AppError(
            "geocode_unavailable",
            "Place lookup is unavailable right now. Retry in a moment.",
            status=503,
            retry_after=exc.retry_after or 15,
        )
    return exc
