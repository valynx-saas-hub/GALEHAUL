import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_returns_ok_without_upstream_calls():
    response = APIClient().get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "routing_configured" in body
    assert "MAPBOX" not in str(body)
