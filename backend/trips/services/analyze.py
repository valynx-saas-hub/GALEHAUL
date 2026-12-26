from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from trips.domain.checkpoints import haversine_miles, sample_checkpoints, GeoPoint
from trips.domain.recommend import RouteScoreInput, recommend_route, summarize_route
from trips.domain.risk import score_checkpoint
from trips.services.cache import ANALYSIS_CACHE, ANALYSIS_TTL
from trips.services.errors import AppError
from trips.services.geocoding import Place, geocode
from trips.services.routing import fetch_routes
from trips.services.weather import (
    LocationForecast,
    fetch_forecasts,
    fetch_timezone,
    location_key,
    weather_at_eta,
)

MAX_FORECAST_DAYS_AHEAD = 14


def analyze_trip(payload: dict) -> tuple[dict, bool]:
    try:
        return _analyze_trip(payload)
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            "analysis_failed",
            "The analysis failed unexpectedly. Retry the same trip.",
            status=503,
            retry_after=10,
        ) from exc


def _analyze_trip(payload: dict) -> tuple[dict, bool]:
    canonical = _canonicalize(payload)
    cache_key = _cache_key(canonical)
    cached = ANALYSIS_CACHE.get(cache_key)
    if cached is not None:
        body = dict(cached)
        body["cache_hit"] = True
        body["request_id"] = str(uuid.uuid4())
        return body, True

    origin = geocode(
        canonical["origin"],
        field="origin",
        country=canonical["origin_country"] or None,
    )
    destination = geocode(
        canonical["destination"],
        field="destination",
        country=canonical["destination_country"] or None,
    )
    _reject_identical(origin, destination)

    origin_tz = fetch_timezone(origin.lat, origin.lon)
    departure_local = _parse_departure(canonical["departure_local"])
    departure_aware = departure_local.replace(tzinfo=ZoneInfo(origin_tz))
    _validate_departure_window(departure_aware)
    departure_utc = departure_aware.astimezone(timezone.utc)

    routes = fetch_routes(origin, destination)
    sampled = []
    weather_points: list[tuple[float, float]] = []
    latest_eta = departure_utc

    for route in routes:
        checkpoints = sample_checkpoints(
            route.coordinates,
            interval_miles=canonical["interval_miles"],
            departure=departure_utc,
            duration=timedelta(minutes=route.duration_minutes),
        )
        sampled.append((route, checkpoints))
        for checkpoint in checkpoints:
            weather_points.append((checkpoint.lat, checkpoint.lon))
            if checkpoint.eta > latest_eta:
                latest_eta = checkpoint.eta

    forecast_days = _forecast_days(latest_eta)
    forecasts = fetch_forecasts(weather_points, forecast_days=forecast_days)

    route_payloads = []
    summaries = []
    for route, checkpoints in sampled:
        checkpoint_payloads = []
        segment_risks = []
        for checkpoint in checkpoints:
            forecast = forecasts.get(location_key(checkpoint.lat, checkpoint.lon))
            if forecast is None:
                weather = weather_at_eta(
                    LocationForecast(
                        lat=checkpoint.lat,
                        lon=checkpoint.lon,
                        timezone=origin_tz,
                        hours=(),
                    ),
                    checkpoint.eta,
                )
                local_tz = origin_tz
            else:
                weather = weather_at_eta(forecast, checkpoint.eta)
                local_tz = forecast.timezone
            risk = score_checkpoint(
                wind_mph=weather.wind_mph,
                rain_in_per_hr=weather.rain_in_per_hr,
                snow_in_per_hr=weather.snow_in_per_hr,
                load_lb=canonical["load_lb"],
            )
            segment_risks.append((risk.overall, checkpoint.segment_miles))
            checkpoint_payloads.append(
                {
                    "index": checkpoint.index,
                    "mile": round(checkpoint.mile, 2),
                    "lat": checkpoint.lat,
                    "lon": checkpoint.lon,
                    "eta_utc": _iso(checkpoint.eta),
                    "eta_local": checkpoint.eta.astimezone(
                        ZoneInfo(local_tz)
                    ).isoformat(),
                    "weather": {
                        "wind_mph": weather.wind_mph,
                        "gust_mph": weather.gust_mph,
                        "rain_in_per_hr": weather.rain_in_per_hr,
                        "snow_in_per_hr": weather.snow_in_per_hr,
                        "source_hour_utc": _iso(weather.source_hour_utc)
                        if weather.source_hour_utc
                        else None,
                        "status": weather.status,
                    },
                    "risk": {
                        "wind": risk.wind.label,
                        "rain": risk.rain.label,
                        "snow": risk.snow.label,
                        "overall": risk.overall.label,
                    },
                    "segment_miles": round(checkpoint.segment_miles, 2),
                }
            )

        summary = summarize_route(
            RouteScoreInput(
                route_id=route.route_id,
                duration_minutes=route.duration_minutes,
                segment_risks=tuple(segment_risks),
            )
        )
        summaries.append(summary)
        route_payloads.append(
            {
                "route_id": route.route_id,
                "label": route.label,
                "distance_miles": round(route.distance_miles, 2),
                "duration_minutes": round(route.duration_minutes, 1),
                "geometry": {"type": "LineString", "coordinates": route.coordinates},
                "summary": {
                    "no_travel_miles": round(summary.no_travel_miles, 2),
                    "severe_miles": round(summary.severe_miles, 2),
                    "high_miles": round(summary.high_miles, 2),
                    "moderate_miles": round(summary.moderate_miles, 2),
                    "low_miles": round(summary.low_miles, 2),
                    "unknown_miles": round(summary.unknown_miles, 2),
                    "average_risk": None
                    if summary.average_risk is None
                    else round(summary.average_risk, 3),
                    "max_risk": summary.max_risk.label,
                    "has_no_travel": summary.no_travel_miles > 0,
                },
                "checkpoints": checkpoint_payloads,
            }
        )

    recommendation = recommend_route(summaries)
    labels = {route["route_id"]: route["label"] for route in route_payloads}
    reason = recommendation.reason
    for route_id, label in labels.items():
        reason = reason.replace(route_id, label)
    destination_tz = fetch_timezone(destination.lat, destination.lon)
    body = {
        "request_id": str(uuid.uuid4()),
        "cache_hit": False,
        "resolved": {
            "origin": {
                "label": origin.label,
                "lat": origin.lat,
                "lon": origin.lon,
                "timezone": origin_tz,
            },
            "destination": {
                "label": destination.label,
                "lat": destination.lat,
                "lon": destination.lon,
                "timezone": destination_tz,
            },
        },
        "departure_utc": _iso(departure_utc),
        "interval_miles": canonical["interval_miles"],
        "load_lb": canonical["load_lb"],
        "route_count": len(route_payloads),
        "recommendation": {
            "route_id": recommendation.route_id,
            "unsafe": recommendation.unsafe,
            "reason": reason,
        },
        "routes": route_payloads,
    }
    ANALYSIS_CACHE.set(cache_key, body, ttl_seconds=ANALYSIS_TTL)
    return body, False


def _canonicalize(payload: dict) -> dict:
    departure = str(payload["departure_local"]).strip()
    parsed = _parse_departure(departure).replace(second=0, microsecond=0)
    return {
        "origin": " ".join(str(payload["origin"]).split()),
        "destination": " ".join(str(payload["destination"]).split()),
        "origin_country": str(payload.get("origin_country") or "").strip().lower(),
        "destination_country": str(payload.get("destination_country") or "").strip().lower(),
        "departure_local": parsed.isoformat(timespec="minutes"),
        "load_lb": int(payload["load_lb"]),
        "interval_miles": int(payload.get("interval_miles") or 25),
    }


def _cache_key(canonical: dict) -> str:
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _parse_departure(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise AppError(
            "validation_error",
            "Departure must be an ISO local datetime.",
            status=400,
            field="departure_local",
        ) from exc
    if parsed.tzinfo is not None:
        raise AppError(
            "validation_error",
            "Send departure as origin-local time without a UTC offset.",
            status=400,
            field="departure_local",
        )
    return parsed


def _validate_departure_window(departure: datetime) -> None:
    now = datetime.now(tz=departure.tzinfo)
    if departure < now - timedelta(hours=1):
        raise AppError(
            "validation_error",
            "Departure cannot be in the past.",
            status=400,
            field="departure_local",
        )
    if departure > now + timedelta(days=MAX_FORECAST_DAYS_AHEAD):
        raise AppError(
            "validation_error",
            "Departure must be within the next 14 days.",
            status=400,
            field="departure_local",
        )


def _reject_identical(origin: Place, destination: Place) -> None:
    distance = haversine_miles(
        GeoPoint(origin.lon, origin.lat),
        GeoPoint(destination.lon, destination.lat),
    )
    if distance < 0.2:
        raise AppError(
            "validation_error",
            "Origin and destination must be different places.",
            status=400,
        )


def _forecast_days(latest_eta: datetime) -> int:
    now = datetime.now(tz=timezone.utc)
    delta = latest_eta - now
    days = int(delta.total_seconds() // 86400) + 2
    return max(1, min(16, days))


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
