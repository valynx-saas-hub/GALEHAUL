from unittest.mock import patch

import pytest

from trips.services.errors import AppError
from trips.services.geocoding import geocode, suggest_places
from trips.services.routing import fetch_routes
from trips.services.geocoding import Place


@patch("trips.services.geocoding.get_json")
def test_geocode_uses_first_mapbox_feature(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "Chicago, Illinois, United States",
                "center": [-87.6298, 41.8781],
                "relevance": 1,
                "place_type": ["place"],
            }
        ]
    }
    place = geocode("Chicago, IL", field="origin")
    assert place.label.startswith("Chicago")
    assert place.lat == 41.8781
    called_url = get_json_mock.call_args[0][0]
    assert "api.mapbox.com" in called_url
    assert "test-token" in called_url
    assert "country=us" not in called_url
    assert "language=en" in called_url
    assert "types=" in called_url


@patch("trips.services.geocoding.get_json")
def test_geocode_passes_country_filter(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "Lahore, Punjab, Pakistan",
                "center": [74.3587, 31.5204],
                "relevance": 1,
                "place_type": ["place"],
            }
        ]
    }
    place = geocode("Lahore", field="origin", country="pk")
    assert place.label.startswith("Lahore")
    assert "country=pk" in get_json_mock.call_args[0][0]


@patch("trips.services.routing.get_json")
def test_fetch_routes_keeps_at_most_three_real_routes(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "code": "Ok",
        "routes": [
            {
                "distance": 1609.344,
                "duration": 600,
                "geometry": {"coordinates": [[-87.6, 41.8], [-87.7, 41.9]]},
            },
            {
                "distance": 1800,
                "duration": 700,
                "geometry": {"coordinates": [[-87.6, 41.8], [-87.8, 41.85]]},
            },
        ],
    }
    origin = Place("a", "A", 41.8, -87.6)
    destination = Place("b", "B", 41.9, -87.7)
    routes = fetch_routes(origin, destination)
    assert len(routes) == 2
    assert routes[0].distance_miles == 1.0
    assert routes[0].label == "Route A"


@patch("trips.services.geocoding.get_json")
def test_geocode_prefers_city_over_fuzzy_street_at_equal_relevance(
    get_json_mock, settings
):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "Buffalo Avenue, East Atlantic Beach, New York 11561, United States",
                "center": [-73.703228, 40.586394],
                "relevance": 1,
                "place_type": ["address"],
            },
            {
                "place_name": "Buffalo, New York, United States",
                "center": [-78.878646, 42.886791],
                "relevance": 1,
                "place_type": ["place"],
            },
        ]
    }
    place = geocode("Buffalo, New York, United States", field="origin", country="us")
    assert place.label.startswith("Buffalo, New York")
    assert place.lat == 42.886791
    assert place.lon == -78.878646


@patch("trips.services.geocoding.get_json")
def test_geocode_keeps_street_when_relevance_is_highest(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "1600 Pennsylvania Avenue Northwest, Washington, District of Columbia 20500, United States",
                "center": [-77.036574, 38.897684],
                "relevance": 1,
                "place_type": ["address"],
            },
            {
                "place_name": "Washington, District of Columbia, United States",
                "center": [-77.036574, 38.895438],
                "relevance": 0.72,
                "place_type": ["place"],
            },
        ]
    }
    place = geocode(
        "1600 Pennsylvania Avenue NW, Washington, DC",
        field="origin",
        country="us",
    )
    assert place.label.startswith("1600 Pennsylvania Avenue")


@patch("trips.services.geocoding.get_json")
def test_geocode_rejects_low_relevance_fuzzy_hit(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "A Praza, San Sadurniño, A Coruña, Spain",
                "center": [-8.0, 43.5],
                "relevance": 0.455556,
                "place_type": ["locality"],
            }
        ]
    }
    with pytest.raises(AppError) as caught:
        geocode("zzzz-not-a-place-qqq", field="origin")
    assert caught.value.code == "geocode_failed"
    assert caught.value.status == 422


@patch("trips.services.geocoding.get_json")
def test_geocode_rejects_country_only_match(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "United States",
                "center": [-98.5, 39.8],
                "relevance": 1,
                "place_type": ["country"],
            }
        ]
    }
    with pytest.raises(AppError) as caught:
        geocode("United States", field="origin")
    assert caught.value.field == "origin"


@patch("trips.services.geocoding.get_json")
def test_suggest_filters_coarse_and_weak_hits(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "features": [
            {
                "place_name": "United States",
                "center": [-98.5, 39.8],
                "relevance": 1,
                "place_type": ["country"],
            },
            {
                "place_name": "Weak match",
                "center": [0, 0],
                "relevance": 0.2,
                "place_type": ["place"],
            },
            {
                "place_name": "Lahore, Punjab, Pakistan",
                "center": [74.3587, 31.5204],
                "relevance": 1,
                "place_type": ["place"],
            },
        ]
    }
    places = suggest_places("Lahore")
    assert [item["label"] for item in places] == ["Lahore, Punjab, Pakistan"]


@patch("trips.services.routing.get_json")
def test_fetch_routes_maps_ocean_crossing_to_no_route(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {"code": "NoRoute", "routes": []}
    origin = Place("a", "A", 41.8, -87.6)
    destination = Place("b", "B", 51.5, -0.12)
    with pytest.raises(AppError) as caught:
        fetch_routes(origin, destination)
    assert caught.value.code == "no_route"
    assert "Ocean" in caught.value.message


@patch("trips.services.routing.get_json")
def test_fetch_routes_rejects_ferry_only_alternatives(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "code": "Ok",
        "routes": [
            {
                "distance": 5000000,
                "duration": 200000,
                "geometry": {
                    "coordinates": [[31.2, 30.0], [31.3, 30.1], [-21.8, 64.1]],
                },
                "legs": [
                    {
                        "steps": [{"mode": "ferry"}],
                        "notifications": [
                            {"type": "violation", "subtype": "exclude_ferry"},
                        ],
                    }
                ],
            }
        ],
    }
    origin = Place("cairo", "Cairo, Egypt", 30.0444, 31.2357)
    destination = Place("reykjavik", "Reykjavik, Iceland", 64.1466, -21.9426)
    with pytest.raises(AppError) as caught:
        fetch_routes(origin, destination)
    assert caught.value.code == "no_route"
    assert "overland" in caught.value.message.lower()
    called_url = get_json_mock.call_args[0][0]
    assert "exclude=ferry" in called_url


@patch("trips.services.routing.get_json")
def test_fetch_routes_keeps_land_route_when_ferry_alternative_exists(get_json_mock, settings):
    settings.MAPBOX_TOKEN = "test-token"
    get_json_mock.return_value = {
        "code": "Ok",
        "routes": [
            {
                "distance": 100000,
                "duration": 3600,
                "geometry": {"coordinates": [[-87.6, 41.8], [-87.5, 41.9]]},
                "legs": [{"steps": [{"mode": "driving"}], "notifications": []}],
            },
            {
                "distance": 90000,
                "duration": 3000,
                "geometry": {"coordinates": [[-87.6, 41.8], [-87.4, 41.85]]},
                "legs": [
                    {
                        "steps": [{"mode": "ferry"}],
                        "notifications": [{"type": "violation", "subtype": "exclude_ferry"}],
                    }
                ],
            },
        ],
    }
    origin = Place("a", "Chicago", 41.8, -87.6)
    destination = Place("b", "Milwaukee", 43.0, -87.9)
    routes = fetch_routes(origin, destination)
    assert len(routes) == 1
    assert routes[0].distance_miles > 0
