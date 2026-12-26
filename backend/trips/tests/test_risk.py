import pytest

from trips.domain.risk import (
    RiskLevel,
    apply_load_to_wind,
    classify_rain,
    classify_snow,
    classify_wind,
    score_checkpoint,
)


@pytest.mark.parametrize(
    ("wind", "rain", "snow", "load", "expected"),
    [
        (24.9, 0, 0, 20000, RiskLevel.LOW),
        (25, 0, 0, 20000, RiskLevel.MODERATE),
        (35, 0, 0, 20000, RiskLevel.HIGH),
        (40, 0, 0, 40000, RiskLevel.HIGH),
        (40, 0, 0, 40001, RiskLevel.SEVERE),
        (45, 0, 0, 30000, RiskLevel.SEVERE),
        (45, 0, 0, 30001, RiskLevel.NO_TRAVEL),
        (55, 0, 0, 10000, RiskLevel.NO_TRAVEL),
        (10, 0.25, 0, 20000, RiskLevel.HIGH),
        (10, 1.00, 0, 20000, RiskLevel.SEVERE),
        (10, 1.01, 0, 20000, RiskLevel.NO_TRAVEL),
        (10, 0, 3.0, 20000, RiskLevel.SEVERE),
        (10, 0, 3.01, 20000, RiskLevel.NO_TRAVEL),
        (10, 0.10, 0.5, 20000, RiskLevel.MODERATE),
        (36, 0.30, 0, 41000, RiskLevel.SEVERE),
    ],
)
def test_qa_boundary_table(wind, rain, snow, load, expected):
    scored = score_checkpoint(
        wind_mph=wind,
        rain_in_per_hr=rain,
        snow_in_per_hr=snow,
        load_lb=load,
    )
    assert scored.overall is expected


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, RiskLevel.LOW),
        (24.999, RiskLevel.LOW),
        (25, RiskLevel.MODERATE),
        (34.9, RiskLevel.MODERATE),
        (35, RiskLevel.HIGH),
        (44.9, RiskLevel.HIGH),
        (45, RiskLevel.SEVERE),
        (54.9, RiskLevel.SEVERE),
        (55, RiskLevel.NO_TRAVEL),
    ],
)
def test_wind_bands(mph, expected):
    assert classify_wind(mph) is expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0.0, RiskLevel.LOW),
        (0.099, RiskLevel.LOW),
        (0.10, RiskLevel.MODERATE),
        (0.249, RiskLevel.MODERATE),
        (0.25, RiskLevel.HIGH),
        (0.499, RiskLevel.HIGH),
        (0.50, RiskLevel.SEVERE),
        (1.00, RiskLevel.SEVERE),
        (1.001, RiskLevel.NO_TRAVEL),
    ],
)
def test_rain_bands(rate, expected):
    assert classify_rain(rate) is expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0.0, RiskLevel.LOW),
        (0.49, RiskLevel.LOW),
        (0.5, RiskLevel.MODERATE),
        (0.99, RiskLevel.MODERATE),
        (1.0, RiskLevel.HIGH),
        (1.99, RiskLevel.HIGH),
        (2.0, RiskLevel.SEVERE),
        (3.0, RiskLevel.SEVERE),
        (3.01, RiskLevel.NO_TRAVEL),
    ],
)
def test_snow_bands(rate, expected):
    assert classify_snow(rate) is expected


def test_load_does_not_change_rain_or_snow():
    scored = score_checkpoint(
        wind_mph=10,
        rain_in_per_hr=0.60,
        snow_in_per_hr=0,
        load_lb=80000,
    )
    assert scored.rain is RiskLevel.SEVERE
    assert scored.overall is RiskLevel.SEVERE


def test_worst_condition_merge():
    scored = score_checkpoint(
        wind_mph=10,
        rain_in_per_hr=0.30,
        snow_in_per_hr=0.6,
        load_lb=20000,
    )
    assert scored.wind is RiskLevel.LOW
    assert scored.rain is RiskLevel.HIGH
    assert scored.snow is RiskLevel.MODERATE
    assert scored.overall is RiskLevel.HIGH


def test_unknown_weather_is_not_treated_as_low():
    scored = score_checkpoint(
        wind_mph=None,
        rain_in_per_hr=0.0,
        snow_in_per_hr=0.0,
        load_lb=20000,
    )
    assert scored.overall is RiskLevel.UNKNOWN


def test_known_severe_outranks_unknown():
    scored = score_checkpoint(
        wind_mph=None,
        rain_in_per_hr=0.60,
        snow_in_per_hr=0.0,
        load_lb=20000,
    )
    assert scored.overall is RiskLevel.SEVERE


def test_negative_weather_is_rejected():
    with pytest.raises(ValueError):
        classify_wind(-1)
    with pytest.raises(ValueError):
        apply_load_to_wind(20, 0)
