from datetime import datetime, timedelta, timezone

import pytest

from trips.domain.checkpoints import (
    GeoPoint,
    haversine_miles,
    nearest_forecast_hour,
    polyline_length_miles,
    sample_checkpoints,
)


def _northbound_polyline(total_miles: float, steps: int = 20) -> list[list[float]]:
    start = GeoPoint(lon=-87.63, lat=41.0)
    # Move north until the sampled polyline is close to the requested length.
    lat_span = total_miles / 69.0
    coords: list[list[float]] = []
    for i in range(steps + 1):
        coords.append([start.lon, start.lat + lat_span * (i / steps)])
    scale = total_miles / polyline_length_miles(coords)
    return [[start.lon, start.lat + lat_span * scale * (i / steps)] for i in range(steps + 1)]


def test_s5_samples_include_origin_interval_marks_and_destination():
    coords = _northbound_polyline(100)
    departure = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
    checkpoints = sample_checkpoints(
        coords,
        interval_miles=25,
        departure=departure,
        duration=timedelta(hours=4),
    )

    miles = [round(point.mile, 1) for point in checkpoints]
    assert miles[0] == 0
    assert miles[-1] == pytest.approx(100, abs=0.3)
    for expected in (25, 50, 75):
        assert any(abs(mile - expected) < 0.3 for mile in miles)

    assert checkpoints[-1].segment_miles == 0
    assert sum(point.segment_miles for point in checkpoints) == pytest.approx(
        checkpoints[-1].mile, abs=0.01
    )


def test_s6_eta_is_halfway_when_checkpoint_is_halfway():
    coords = _northbound_polyline(100)
    departure = datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)
    checkpoints = sample_checkpoints(
        coords,
        interval_miles=25,
        departure=departure,
        duration=timedelta(hours=4),
    )
    midpoint = next(point for point in checkpoints if abs(point.mile - 50) < 0.3)
    assert midpoint.eta == departure + timedelta(hours=2)


def test_short_route_keeps_origin_and_destination_only():
    coords = [[-87.63, 41.88], [-87.63, 41.90]]
    checkpoints = sample_checkpoints(
        coords,
        interval_miles=25,
        departure=datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc),
        duration=timedelta(minutes=20),
    )
    assert len(checkpoints) == 2
    assert checkpoints[0].mile == 0
    assert checkpoints[1].segment_miles == 0


def test_invalid_interval_is_rejected():
    with pytest.raises(ValueError):
        sample_checkpoints(
            [[-87.63, 41.88], [-87.62, 41.89]],
            interval_miles=15,
            departure=datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc),
            duration=timedelta(hours=1),
        )


def test_naive_departure_is_rejected():
    with pytest.raises(ValueError):
        sample_checkpoints(
            [[-87.63, 41.88], [-87.62, 41.89]],
            interval_miles=25,
            departure=datetime(2026, 12, 27, 6, 0),
            duration=timedelta(hours=1),
        )


def test_nearest_forecast_hour_rounds_at_thirty_minutes():
    eta = datetime(2026, 12, 27, 8, 29, tzinfo=timezone.utc)
    assert nearest_forecast_hour(eta) == datetime(2026, 12, 27, 8, 0, tzinfo=timezone.utc)
    eta = datetime(2026, 12, 27, 8, 30, tzinfo=timezone.utc)
    assert nearest_forecast_hour(eta) == datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)


def test_haversine_zero_for_identical_points():
    point = GeoPoint(lon=-104.99, lat=39.74)
    assert haversine_miles(point, point) == 0
