"""Weather and load risk classification.

Thresholds and load upgrades follow docs/00-PRD.md. Boundary values that the
brief listed in two bands belong to the worse band.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from trips.domain.units import require_non_negative


class RiskLevel(IntEnum):
    UNKNOWN = 0
    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5

    @property
    def label(self) -> str:
        return {
            RiskLevel.UNKNOWN: "Unknown",
            RiskLevel.LOW: "Low",
            RiskLevel.MODERATE: "Moderate",
            RiskLevel.HIGH: "High",
            RiskLevel.SEVERE: "Severe",
            RiskLevel.NO_TRAVEL: "No Travel",
        }[self]


LOAD_WIND_NO_TRAVEL_LB = 30_000
LOAD_WIND_SEVERE_LB = 40_000


@dataclass(frozen=True)
class CheckpointRisk:
    wind: RiskLevel
    rain: RiskLevel
    snow: RiskLevel
    overall: RiskLevel


def classify_wind(wind_mph: float) -> RiskLevel:
    wind_mph = require_non_negative(wind_mph, "wind_mph")
    if wind_mph < 25:
        return RiskLevel.LOW
    if wind_mph < 35:
        return RiskLevel.MODERATE
    if wind_mph < 45:
        return RiskLevel.HIGH
    if wind_mph < 55:
        return RiskLevel.SEVERE
    return RiskLevel.NO_TRAVEL


def classify_rain(rain_in_per_hr: float) -> RiskLevel:
    rain_in_per_hr = require_non_negative(rain_in_per_hr, "rain_in_per_hr")
    if rain_in_per_hr < 0.10:
        return RiskLevel.LOW
    if rain_in_per_hr < 0.25:
        return RiskLevel.MODERATE
    if rain_in_per_hr < 0.50:
        return RiskLevel.HIGH
    if rain_in_per_hr <= 1.00:
        return RiskLevel.SEVERE
    return RiskLevel.NO_TRAVEL


def classify_snow(snow_in_per_hr: float) -> RiskLevel:
    snow_in_per_hr = require_non_negative(snow_in_per_hr, "snow_in_per_hr")
    if snow_in_per_hr < 0.5:
        return RiskLevel.LOW
    if snow_in_per_hr < 1.0:
        return RiskLevel.MODERATE
    if snow_in_per_hr < 2.0:
        return RiskLevel.HIGH
    if snow_in_per_hr <= 3.0:
        return RiskLevel.SEVERE
    return RiskLevel.NO_TRAVEL


def apply_load_to_wind(wind_mph: float, load_lb: int) -> RiskLevel:
    if load_lb <= 0:
        raise ValueError(f"load_lb must be > 0, got {load_lb}")

    wind_mph = require_non_negative(wind_mph, "wind_mph")
    base = classify_wind(wind_mph)

    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL
    if 45 <= wind_mph < 55 and load_lb > LOAD_WIND_NO_TRAVEL_LB:
        return RiskLevel.NO_TRAVEL
    if 35 <= wind_mph < 45 and load_lb > LOAD_WIND_SEVERE_LB:
        return RiskLevel.SEVERE
    return base


def worst_risk(*levels: RiskLevel) -> RiskLevel:
    known = [level for level in levels if level is not RiskLevel.UNKNOWN]
    if not known:
        return RiskLevel.UNKNOWN
    if any(level is RiskLevel.UNKNOWN for level in levels):
        # A missing condition cannot be treated as Low. If every known
        # condition is Low, the checkpoint stays Unknown.
        current = max(known)
        return current if current > RiskLevel.LOW else RiskLevel.UNKNOWN
    return max(levels)


def score_checkpoint(
    *,
    wind_mph: float | None,
    rain_in_per_hr: float | None,
    snow_in_per_hr: float | None,
    load_lb: int,
) -> CheckpointRisk:
    wind = (
        RiskLevel.UNKNOWN
        if wind_mph is None
        else apply_load_to_wind(wind_mph, load_lb)
    )
    rain = (
        RiskLevel.UNKNOWN
        if rain_in_per_hr is None
        else classify_rain(rain_in_per_hr)
    )
    snow = (
        RiskLevel.UNKNOWN
        if snow_in_per_hr is None
        else classify_snow(snow_in_per_hr)
    )
    return CheckpointRisk(
        wind=wind,
        rain=rain,
        snow=snow,
        overall=worst_risk(wind, rain, snow),
    )
