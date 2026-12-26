"""Unit conversions used by scoring and sampling."""

from __future__ import annotations

METERS_PER_MILE = 1609.344
CM_PER_INCH = 2.54
MM_PER_INCH = 25.4


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def miles_to_meters(miles: float) -> float:
    return miles * METERS_PER_MILE


def cm_to_inches(centimeters: float) -> float:
    return centimeters / CM_PER_INCH


def mm_to_inches(millimeters: float) -> float:
    return millimeters / MM_PER_INCH


def require_non_negative(value: float, name: str) -> float:
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")
    return value
