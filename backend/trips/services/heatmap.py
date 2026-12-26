from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from trips.domain.corridor import grid_points, grid_shape, pad_bbox, validate_bbox
from trips.domain.risk import score_checkpoint
from trips.services.cache import HEATMAP_CACHE, HEATMAP_TTL
from trips.services.errors import AppError
from trips.services.weather import (
    LocationForecast,
    fetch_forecasts,
    location_key,
    weather_at_eta,
)

MAX_HOURS = 48


def build_heatmap(payload: dict) -> tuple[dict, bool]:
    try:
        return _build_heatmap(payload)
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            "heatmap_failed",
            "The corridor heatmap failed unexpectedly. Retry in a moment.",
            status=503,
            retry_after=10,
        ) from exc


def _build_heatmap(payload: dict) -> tuple[dict, bool]:
    canonical = _canonicalize(payload)
    cache_key = _cache_key(canonical)
    cached = HEATMAP_CACHE.get(cache_key)
    if cached is not None:
        body = dict(cached)
        body["cache_hit"] = True
        body["request_id"] = str(uuid.uuid4())
        return body, True

    raw_bbox = tuple(canonical["bbox"])
    try:
        validate_bbox(raw_bbox)
        corridor = pad_bbox(raw_bbox)
        validate_bbox(corridor)
    except ValueError as exc:
        raise AppError(
            "validation_error",
            str(exc),
            status=400,
            field="bbox",
        ) from exc

    rows, cols = grid_shape(corridor)
    points = grid_points(corridor, rows=rows, cols=cols)
    departure = datetime.fromisoformat(canonical["departure_utc"].replace("Z", "+00:00"))
    latest = departure + timedelta(hours=canonical["hours"])
    forecasts = fetch_forecasts(points, forecast_days=_forecast_days(latest))

    hours = []
    for offset in range(canonical["hours"] + 1):
        eta = departure + timedelta(hours=offset)
        hour_points = []
        for lat, lon in points:
            forecast = forecasts.get(location_key(lat, lon)) or LocationForecast(
                lat=lat,
                lon=lon,
                timezone="UTC",
                hours=(),
            )
            weather = weather_at_eta(forecast, eta)
            risk = score_checkpoint(
                wind_mph=weather.wind_mph,
                rain_in_per_hr=weather.rain_in_per_hr,
                snow_in_per_hr=weather.snow_in_per_hr,
                load_lb=canonical["load_lb"],
            )
            hour_points.append(
                {
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "risk": risk.overall.label,
                    "wind_mph": weather.wind_mph,
                    "rain_in_per_hr": weather.rain_in_per_hr,
                    "snow_in_per_hr": weather.snow_in_per_hr,
                }
            )
        hours.append({"hour_offset": offset, "points": hour_points})

    body = {
        "request_id": str(uuid.uuid4()),
        "cache_hit": False,
        "bbox": [round(value, 4) for value in corridor],
        "departure_utc": canonical["departure_utc"],
        "load_lb": canonical["load_lb"],
        "grid_size": max(rows, cols),
        "grid_rows": rows,
        "grid_cols": cols,
        "hours": hours,
    }
    HEATMAP_CACHE.set(cache_key, body, ttl_seconds=HEATMAP_TTL)
    return body, False


def _canonicalize(payload: dict) -> dict:
    bbox = [round(float(value), 2) for value in payload["bbox"]]
    parsed = _parse_departure(str(payload["departure_utc"]).strip())
    hours = int(payload.get("hours") or MAX_HOURS)
    return {
        "bbox": bbox,
        "departure_utc": parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "load_lb": int(payload["load_lb"]),
        "hours": hours,
    }


def _parse_departure(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AppError(
            "validation_error",
            "departure_utc must be an ISO-8601 UTC timestamp.",
            status=400,
            field="departure_utc",
        ) from exc
    if parsed.tzinfo is None:
        raise AppError(
            "validation_error",
            "departure_utc must include a UTC offset.",
            status=400,
            field="departure_utc",
        )
    return parsed


def _forecast_days(latest_eta: datetime) -> int:
    now = datetime.now(tz=timezone.utc)
    delta = latest_eta - now
    days = int(delta.total_seconds() // 86400) + 2
    return max(1, min(16, days))


def _cache_key(canonical: dict) -> str:
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
