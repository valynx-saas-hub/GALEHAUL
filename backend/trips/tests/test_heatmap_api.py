from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from rest_framework.test import APIClient

from trips.services.weather import HourlyWeather, LocationForecast

HEATMAP_URL = "/api/v1/trips/heatmap"


def _payload(**overrides):
    departure = (datetime.now(tz=timezone.utc) + timedelta(days=1)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    body = {
        "bbox": [-104.99, 39.74, -87.63, 41.88],
        "departure_utc": departure.isoformat().replace("+00:00", "Z"),
        "load_lb": 35000,
        "hours": 48,
    }
    body.update(overrides)
    return body


def _forecasts_for(points, forecast_days):
    start = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
    hours = tuple(
        HourlyWeather(
            local_time=start + timedelta(hours=offset),
            wind_mph=12.0,
            gust_mph=16.0,
            rain_in_per_hr=0.0,
            snow_in_per_hr=0.0,
            utc_time=(start + timedelta(hours=offset)).replace(tzinfo=timezone.utc),
        )
        for offset in range(120)
    )
    result = {}
    for lat, lon in points:
        key = (round(lat, 2), round(lon, 2))
        result[key] = LocationForecast(
            lat=key[0],
            lon=key[1],
            timezone="UTC",
            hours=hours,
        )
    return result


def test_heatmap_rejects_bad_bbox():
    response = APIClient().post(
        HEATMAP_URL,
        _payload(bbox=[-87.63, 41.88, -104.99, 39.74]),
        format="json",
    )
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "bbox"


def test_heatmap_rejects_naive_departure():
    response = APIClient().post(
        HEATMAP_URL,
        _payload(departure_utc="2026-12-28T12:00:00"),
        format="json",
    )
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "departure_utc"


@patch("trips.services.heatmap.fetch_forecasts", side_effect=_forecasts_for)
def test_heatmap_returns_hourly_grid_and_cache_hit(_forecasts_mock):
    client = APIClient()
    first = client.post(HEATMAP_URL, _payload(), format="json")
    assert first.status_code == 200, first.json()
    body = first.json()
    assert body["cache_hit"] is False
    assert body["grid_cols"] > body["grid_rows"]
    assert len(body["hours"]) == 49
    assert body["hours"][0]["hour_offset"] == 0
    assert body["hours"][48]["hour_offset"] == 48
    assert len(body["hours"][0]["points"]) == body["grid_rows"] * body["grid_cols"]
    assert 36 <= len(body["hours"][0]["points"]) <= 216
    assert body["hours"][0]["points"][0]["risk"] in {
        "Low",
        "Moderate",
        "High",
        "Severe",
        "No Travel",
        "Unknown",
    }
    assert first["X-Cache"] == "MISS"

    second = client.post(HEATMAP_URL, _payload(), format="json")
    assert second.status_code == 200
    assert second.json()["cache_hit"] is True
    assert second["X-Cache"] == "HIT"


@patch("trips.services.heatmap.fetch_forecasts", side_effect=_forecasts_for)
def test_heatmap_load_rule_can_raise_wind_risk(_forecasts_mock):
    def windy(points, forecast_days):
        forecasts = _forecasts_for(points, forecast_days)
        updated = {}
        for key, forecast in forecasts.items():
            hours = tuple(
                HourlyWeather(
                    local_time=hour.local_time,
                    wind_mph=40.0,
                    gust_mph=48.0,
                    rain_in_per_hr=0.0,
                    snow_in_per_hr=0.0,
                    utc_time=hour.utc_time,
                )
                for hour in forecast.hours
            )
            updated[key] = LocationForecast(
                lat=forecast.lat,
                lon=forecast.lon,
                timezone=forecast.timezone,
                hours=hours,
            )
        return updated

    _forecasts_mock.side_effect = windy
    light = APIClient().post(HEATMAP_URL, _payload(load_lb=35000), format="json")
    heavy = APIClient().post(HEATMAP_URL, _payload(load_lb=45000), format="json")
    assert light.status_code == 200
    assert heavy.status_code == 200
    assert light.json()["hours"][0]["points"][0]["risk"] == "High"
    assert heavy.json()["hours"][0]["points"][0]["risk"] == "Severe"
