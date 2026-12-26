"""Corridor bounding box padding and heatmap grid sampling."""

from __future__ import annotations

import math

PAD_MILES = 25.0
GRID_SIZE = 10
TARGET_POINTS = 120
MIN_AXIS = 6
MAX_COLS = 18
MAX_ROWS = 12
MAX_LON_SPAN = 60.0
MAX_LAT_SPAN = 40.0
MILES_PER_DEG_LAT = 69.0


def pad_bbox(
    bbox: tuple[float, float, float, float],
    *,
    pad_miles: float = PAD_MILES,
) -> tuple[float, float, float, float]:
    west, south, east, north = bbox
    mid_lat = (south + north) / 2.0
    lat_pad = pad_miles / MILES_PER_DEG_LAT
    lon_scale = max(0.2, math.cos(math.radians(mid_lat)))
    lon_pad = pad_miles / (MILES_PER_DEG_LAT * lon_scale)
    return (
        max(-180.0, west - lon_pad),
        max(-90.0, south - lat_pad),
        min(180.0, east + lon_pad),
        min(90.0, north + lat_pad),
    )


def validate_bbox(bbox: tuple[float, float, float, float]) -> None:
    west, south, east, north = bbox
    if not (-180.0 <= west <= 180.0 and -180.0 <= east <= 180.0):
        raise ValueError("Longitude must be between -180 and 180.")
    if not (-90.0 <= south <= 90.0 and -90.0 <= north <= 90.0):
        raise ValueError("Latitude must be between -90 and 90.")
    if west >= east or south >= north:
        raise ValueError("Bounding box must have west < east and south < north.")
    if (east - west) > MAX_LON_SPAN or (north - south) > MAX_LAT_SPAN:
        raise ValueError("Corridor is too large for a heatmap grid.")


def grid_shape(bbox: tuple[float, float, float, float]) -> tuple[int, int]:
    west, south, east, north = bbox
    mid_lat = (south + north) / 2.0
    lon_scale = max(0.2, math.cos(math.radians(mid_lat)))
    lon_miles = max(1.0, (east - west) * MILES_PER_DEG_LAT * lon_scale)
    lat_miles = max(1.0, (north - south) * MILES_PER_DEG_LAT)
    aspect = lon_miles / lat_miles
    cols = int(round((TARGET_POINTS * aspect) ** 0.5))
    cols = max(MIN_AXIS, min(MAX_COLS, cols))
    rows = int(round(TARGET_POINTS / cols))
    rows = max(MIN_AXIS, min(MAX_ROWS, rows))
    return rows, cols


def grid_points(
    bbox: tuple[float, float, float, float],
    *,
    size: int | None = None,
    rows: int | None = None,
    cols: int | None = None,
) -> list[tuple[float, float]]:
    if rows is None or cols is None:
        if size is None:
            rows, cols = grid_shape(bbox)
        else:
            rows = cols = size
    if rows < 2 or cols < 2:
        raise ValueError("Grid size must be at least 2.")
    west, south, east, north = bbox
    points: list[tuple[float, float]] = []
    for row in range(rows):
        lat = south + (north - south) * row / (rows - 1)
        for col in range(cols):
            lon = west + (east - west) * col / (cols - 1)
            points.append((lat, lon))
    return points
