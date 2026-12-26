from unittest.mock import patch

from rest_framework.test import APIClient


SUGGEST_URL = "/api/v1/places/suggest"


@patch("trips.api.views.suggest_places")
def test_suggest_returns_places(suggest_mock):
    suggest_mock.return_value = [
        {"label": "Lahore, Punjab, Pakistan", "lat": 31.52, "lon": 74.36}
    ]
    response = APIClient().get(SUGGEST_URL, {"q": "Lahore", "country": "pk"})
    assert response.status_code == 200
    assert response.json()["places"][0]["label"].startswith("Lahore")
    suggest_mock.assert_called_once_with("Lahore", country="pk")


def test_suggest_rejects_short_query():
    response = APIClient().get(SUGGEST_URL, {"q": "L"})
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "q"


def test_suggest_rejects_bad_country():
    response = APIClient().get(SUGGEST_URL, {"q": "Lahore", "country": "pakistan"})
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "country"
