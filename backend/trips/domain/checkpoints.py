"""Sample a route polyline by distance and assign arrival times."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

ALLOWED_INTERVALS = frozenset({10, 25, 50})
EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class GeoPoint:
    lon: float
    lat: float


@dataclass(frozen=True)
class Checkpoint:
    index: int
    mile: float
    lon: float
    lat: float
    eta: datetime
    segment_miles: float


def haversine_miles(a: GeoPoint, b: GeoPoint) -> float:
    lat1 = math.radians(a.lat)
    lat2 = math.radians(b.lat)
    dlat = lat2 - lat1
    dlon = math.radians(b.lon - a.lon)
    hav = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(hav)))


def _as_points(coordinates: list[list[float]] | list[tuple[float, float]]) -> list[GeoPoint]:
    if len(coordinates) < 2:
        raise ValueError("A route needs at least two coordinates")
    points: list[GeoPoint] = []
    for pair in coordinates:
        if len(pair) < 2:
            raise ValueError("Each coordinate must be [lon, lat]")
        points.append(GeoPoint(lon=float(pair[0]), lat=float(pair[1])))
    return points


def polyline_length_miles(coordinates: list[list[float]] | list[tuple[float, float]]) -> float:
    points = _as_points(coordinates)
    return sum(haversine_miles(points[i], points[i + 1]) for i in range(len(points) - 1))


def _point_at_mile(points: list[GeoPoint], target_mile: float) -> GeoPoint:
    remaining = target_mile
    for start, end in zip(points, points[1:]):
        span = haversine_miles(start, end)
        if span == 0:
            continue
        if remaining <= span:
            t = remaining / span
            return GeoPoint(
                lon=start.lon + (end.lon - start.lon) * t,
                lat=start.lat + (end.lat - start.lat) * t,
            )
        remaining -= span
    return points[-1]


def sample_checkpoints(
    coordinates: list[list[float]] | list[tuple[float, float]],
    *,
    interval_miles: int,
    departure: datetime,
    duration: timedelta,
) -> list[Checkpoint]:
    if interval_miles not in ALLOWED_INTERVALS:
        raise ValueError(f"interval_miles must be one of {sorted(ALLOWED_INTERVALS)}")
    if departure.tzinfo is None:
        raise ValueError("departure must be timezone-aware")
    if duration.total_seconds() < 0:
        raise ValueError("duration must be >= 0")

    points = _as_points(coordinates)
    total_miles = sum(haversine_miles(points[i], points[i + 1]) for i in range(len(points) - 1))

    miles = [0.0]
    next_mark = float(interval_miles)
    while next_mark < total_miles:
        miles.append(next_mark)
        next_mark += interval_miles
    if miles[-1] != total_miles:
        miles.append(total_miles)

    checkpoints: list[Checkpoint] = []
    for index, mile in enumerate(miles):
        point = points[0] if mile == 0 else _point_at_mile(points, mile)
        fraction = 0.0 if total_miles == 0 else mile / total_miles
        eta = departure + duration * fraction
        next_mile = miles[index + 1] if index + 1 < len(miles) else mile
        checkpoints.append(
            Checkpoint(
                index=index,
                mile=mile,
                lon=point.lon,
                lat=point.lat,
                eta=eta,
                segment_miles=max(0.0, next_mile - mile),
            )
        )
    return checkpoints


def nearest_forecast_hour(eta: datetime) -> datetime:
    """Round to the nearest hour, ties go forward to match 'at arrival'."""
    if eta.tzinfo is None:
        raise ValueError("eta must be timezone-aware")
    floor = eta.replace(minute=0, second=0, microsecond=0)
    if eta - floor >= timedelta(minutes=30):
        return floor + timedelta(hours=1)
    return floor
