from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from trips.domain.checkpoints import nearest_forecast_hour
from trips.services.cache import WEATHER_CACHE, WEATHER_TTL
from trips.services.errors import AppError
from trips.services.http import get_json

CHUNK_SIZE = 30


@dataclass(frozen=True)
class HourlyWeather:
    local_time: datetime
    wind_mph: float | None
    gust_mph: float | None
    rain_in_per_hr: float | None
    snow_in_per_hr: float | None
    utc_time: datetime | None = None


@dataclass(frozen=True)
class LocationForecast:
    lat: float
    lon: float
    timezone: str
    hours: tuple[HourlyWeather, ...]


@dataclass(frozen=True)
class CheckpointWeather:
    wind_mph: float | None
    gust_mph: float | None
    rain_in_per_hr: float | None
    snow_in_per_hr: float | None
    source_hour_utc: datetime | None
    status: str


def round_coord(value: float) -> float:
    return round(value, 2)


def location_key(lat: float, lon: float) -> tuple[float, float]:
    return (round_coord(lat), round_coord(lon))


def fetch_timezone(lat: float, lon: float) -> str:
    forecast = fetch_forecasts([(lat, lon)], forecast_days=1)[location_key(lat, lon)]
    return forecast.timezone


def fetch_forecasts(
    points: list[tuple[float, float]],
    *,
    forecast_days: int,
) -> dict[tuple[float, float], LocationForecast]:
    unique: list[tuple[float, float]] = []
    seen: set[tuple[float, float]] = set()
    for lat, lon in points:
        key = location_key(lat, lon)
        if key not in seen:
            seen.add(key)
            unique.append(key)

    results: dict[tuple[float, float], LocationForecast] = {}
    missing: list[tuple[float, float]] = []
    days = max(1, min(16, forecast_days))

    for key in unique:
        cached = WEATHER_CACHE.get(f"wx:{key[0]}:{key[1]}:{days}")
        if cached is None:
            missing.append(key)
        else:
            results[key] = cached

    for start in range(0, len(missing), CHUNK_SIZE):
        chunk = missing[start : start + CHUNK_SIZE]
        fetched = _fetch_chunk(chunk, forecast_days=days)
        results.update(fetched)

    return results


def weather_at_eta(forecast: LocationForecast, eta_utc: datetime) -> CheckpointWeather:
    if not forecast.hours:
        return CheckpointWeather(None, None, None, None, None, "unknown")

    target_utc = nearest_forecast_hour(eta_utc)
    if all(hour.utc_time is not None for hour in forecast.hours):
        nearest = min(
            forecast.hours,
            key=lambda hour: abs(hour.utc_time - target_utc),  # type: ignore[operator]
        )
        source_utc = nearest.utc_time
        delta = abs(source_utc - target_utc) if source_utc is not None else timedelta.max
    else:
        zone = _zone(forecast.timezone)
        target_naive = target_utc.astimezone(zone).replace(
            tzinfo=None, minute=0, second=0, microsecond=0
        )
        nearest = min(
            forecast.hours,
            key=lambda hour: abs(hour.local_time - target_naive),
        )
        source_utc = nearest.local_time.replace(tzinfo=zone).astimezone(timezone.utc)
        delta = abs(nearest.local_time - target_naive)

    if source_utc is None or delta > timedelta(minutes=30):
        return CheckpointWeather(None, None, None, None, None, "unknown")

    return CheckpointWeather(
        wind_mph=nearest.wind_mph,
        gust_mph=nearest.gust_mph,
        rain_in_per_hr=nearest.rain_in_per_hr,
        snow_in_per_hr=nearest.snow_in_per_hr,
        source_hour_utc=source_utc,
        status="ok",
    )


def _fetch_chunk(
    points: list[tuple[float, float]],
    *,
    forecast_days: int,
) -> dict[tuple[float, float], LocationForecast]:
    query = urlencode(
        {
            "latitude": ",".join(f"{lat:.2f}" for lat, _lon in points),
            "longitude": ",".join(f"{lon:.2f}" for _lat, lon in points),
            "hourly": "wind_speed_10m,wind_gusts_10m,rain,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "auto",
            "timeformat": "unixtime",
            "forecast_days": str(forecast_days),
        }
    )
    try:
        payload = get_json(f"https://api.open-meteo.com/v1/forecast?{query}")
    except AppError as exc:
        raise _wrap_weather_error(exc) from exc
    rows = payload if isinstance(payload, list) else [payload]
    if len(rows) != len(points):
        raise AppError(
            "weather_failed",
            "Weather data was incomplete for this corridor.",
            status=503,
        )

    forecasts: dict[tuple[float, float], LocationForecast] = {}
    for key, row in zip(points, rows):
        if not isinstance(row, dict):
            raise AppError(
                "weather_failed",
                "Weather data was incomplete for this corridor.",
                status=503,
            )
        forecast = _parse_location(key, row)
        WEATHER_CACHE.set(
            f"wx:{key[0]}:{key[1]}:{forecast_days}",
            forecast,
            ttl_seconds=WEATHER_TTL,
        )
        forecasts[key] = forecast
    return forecasts


def _parse_location(key: tuple[float, float], row: dict) -> LocationForecast:
    hourly = row.get("hourly") or {}
    times = hourly.get("time") or []
    timezone_name = _safe_timezone_name(row.get("timezone"))
    zone = _zone(timezone_name)
    hours: list[HourlyWeather] = []
    for index, stamp in enumerate(times):
        parsed = _parse_hour_stamp(stamp, zone)
        if parsed is None:
            continue
        local_time, utc_time = parsed
        hours.append(
            HourlyWeather(
                local_time=local_time,
                wind_mph=_number(hourly.get("wind_speed_10m"), index),
                gust_mph=_number(hourly.get("wind_gusts_10m"), index),
                rain_in_per_hr=_number(hourly.get("rain"), index),
                snow_in_per_hr=_number(hourly.get("snowfall"), index),
                utc_time=utc_time,
            )
        )
    return LocationForecast(
        lat=key[0],
        lon=key[1],
        timezone=timezone_name,
        hours=tuple(hours),
    )


def _parse_hour_stamp(
    stamp: object, zone: ZoneInfo
) -> tuple[datetime, datetime] | None:
    if isinstance(stamp, (int, float)) or (
        isinstance(stamp, str) and stamp.isdigit()
    ):
        try:
            utc_time = datetime.fromtimestamp(int(stamp), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
        return utc_time.astimezone(zone).replace(tzinfo=None), utc_time
    try:
        parsed = datetime.fromisoformat(str(stamp))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        utc_time = parsed.replace(tzinfo=zone).astimezone(timezone.utc)
        return parsed, utc_time
    utc_time = parsed.astimezone(timezone.utc)
    return parsed.astimezone(zone).replace(tzinfo=None), utc_time


def _number(values: list | None, index: int) -> float | None:
    if not values or index >= len(values) or values[index] is None:
        return None
    try:
        return float(values[index])
    except (TypeError, ValueError):
        return None


def _safe_timezone_name(value: object) -> str:
    name = str(value or "UTC")
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return "UTC"
    return name


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return ZoneInfo("UTC")


def _wrap_weather_error(exc: AppError) -> AppError:
    if exc.code == "upstream_rate_limited":
        return AppError(
            "weather_failed",
            "The weather provider is rate limiting requests. Try again shortly.",
            status=503,
            retry_after=exc.retry_after,
        )
    if exc.code in {"upstream_failed", "upstream_auth"}:
        return AppError(
            "weather_failed",
            "Forecast weather is unavailable right now. Retry in a moment.",
            status=503,
            retry_after=exc.retry_after or 15,
        )
    return exc
