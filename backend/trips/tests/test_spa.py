import pytest
from django.test import Client, override_settings


@pytest.mark.django_db
def test_api_health_unaffected_when_spa_missing():
    client = Client()
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.django_db
def test_spa_route_404_when_not_built(tmp_path):
    with override_settings(SPA_ROOT=tmp_path / "empty_spa"):
        client = Client()
        response = client.get("/")
        assert response.status_code == 404
        assert b"Frontend not built" in response.content