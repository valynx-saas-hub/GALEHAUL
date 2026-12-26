from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from trips.services.errors import AppError
from trips.services.geocoding import Place
from trips.services.routing import RouteOption
from trips.services.weather import CheckpointWeather, HourlyWeather, LocationForecast


ANALYZE_URL = "/api/v1/trips/analyze"


def _payload(departure_local: str, **overrides):
    body = {
        "origin": "Chicago, IL",
        "destination": "Denver, CO",
        "departure_local": departure_local,
        "load_lb": 35000,
        "interval_miles": 25,
    }
    body.update(overrides)
    return body


def test_analyze_rejects_invalid_interval(departure_local):
    response = APIClient().post(
        ANALYZE_URL, _payload(departure_local, interval_miles=15), format="json"
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["field"] == "interval_miles"


def test_analyze_rejects_bad_load(departure_local):
    response = APIClient().post(
        ANALYZE_URL, _payload(departure_local, load_lb=0), format="json"
    )
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "load_lb"


def test_analyze_rejects_oversized_origin(departure_local):
    response = APIClient().post(
        ANALYZE_URL, _payload(departure_local, origin="x" * 121), format="json"
    )
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "origin"


def test_analyze_without_mapbox_token_fails_closed(departure_local, settings):
    settings.MAPBOX_TOKEN = ""
    response = APIClient().post(ANALYZE_URL, _payload(departure_local), format="json")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "routing_unconfigured"


def _fake_places():
    origin = Place("Chicago, IL", "Chicago, Illinois, United States", 41.88, -87.63)
    destination = Place("Denver, CO", "Denver, Colorado, United States", 39.74, -104.99)
    return origin, destination


def _fake_route():
    return RouteOption(
        route_id="route_1",
        label="Route A",
        distance_miles=100.0,
        duration_minutes=120.0,
        coordinates=[[-87.63, 41.88], [-104.99, 39.74]],
    )


def _forecasts_for(points, forecast_days):
    result = {}
    start = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=12)
    hours = tuple(
        HourlyWeather(
            local_time=start + timedelta(hours=offset),
            wind_mph=12.0,
            gust_mph=16.0,
            rain_in_per_hr=0.0,
            snow_in_per_hr=0.0,
        )
        for offset in range(96)
    )
    for lat, lon in points:
        key = (round(lat, 2), round(lon, 2))
        result[key] = LocationForecast(
            lat=key[0],
            lon=key[1],
            timezone="America/Chicago",
            hours=hours,
        )
    return result


@patch("trips.services.analyze.fetch_timezone", return_value="America/Chicago")
@patch("trips.services.analyze.fetch_forecasts", side_effect=_forecasts_for)
@patch("trips.services.analyze.fetch_routes")
@patch("trips.services.analyze.geocode")
def test_analyze_happy_path_and_cache_hit(
    geocode_mock,
    routes_mock,
    _forecasts_mock,
    _tz_mock,
    departure_local,
):
    origin, destination = _fake_places()
    geocode_mock.side_effect = [origin, destination]
    routes_mock.return_value = [_fake_route()]

    client = APIClient()
    first = client.post(ANALYZE_URL, _payload(departure_local), format="json")
    assert first.status_code == 200, first.json()
    body = first.json()
    assert body["cache_hit"] is False
    assert body["route_count"] == 1
    assert body["recommendation"]["route_id"] == "route_1"
    assert "Route A" in body["recommendation"]["reason"]
    assert "route_1" not in body["recommendation"]["reason"]
    assert body["resolved"]["origin"]["label"].startswith("Chicago")
    assert body["routes"][0]["checkpoints"]
    assert first["X-Cache"] == "MISS"

    second = client.post(ANALYZE_URL, _payload(departure_local), format="json")
    assert second.status_code == 200
    assert second.json()["cache_hit"] is True
    assert second["X-Cache"] == "HIT"
    assert routes_mock.call_count == 1


@patch("trips.services.analyze.geocode")
def test_analyze_geocode_failure_is_422(geocode_mock, departure_local):
    geocode_mock.side_effect = AppError(
        "geocode_failed",
        "Could not find that origin.",
        status=422,
        field="origin",
    )
    response = APIClient().post(
        ANALYZE_URL, _payload(departure_local, origin="zzzz-not-a-place"), format="json"
    )
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "origin"


@patch("trips.api.views.suggest_places", return_value=[])
@patch("trips.api.views.analyze_trip")
def test_analyze_throttle_ignores_health_and_suggest_traffic(
    analyze_mock,
    _suggest_mock,
    departure_local,
):
    analyze_mock.return_value = (
        {"request_id": "abc", "cache_hit": False, "route_count": 1},
        False,
    )
    client = APIClient()
    for _ in range(12):
        assert client.get("/api/health").status_code == 200
    for _ in range(8):
        assert client.get("/api/v1/places/suggest", {"q": "Chicago"}).status_code == 200

    statuses = [
        client.post(ANALYZE_URL, _payload(departure_local), format="json").status_code
        for _ in range(3)
    ]
    assert statuses == [200, 200, 200]


@patch("trips.api.views.analyze_trip")
def test_analyze_throttle_returns_429(analyze_mock, departure_local):
    analyze_mock.return_value = (
        {"request_id": "abc", "cache_hit": False, "route_count": 1},
        False,
    )
    client = APIClient()
    statuses = [
        client.post(ANALYZE_URL, _payload(departure_local), format="json").status_code
        for _ in range(21)
    ]
    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429
    last = client.post(ANALYZE_URL, _payload(departure_local), format="json")
    assert last.status_code == 429
    assert last.json()["error"]["code"] == "rate_limited"
