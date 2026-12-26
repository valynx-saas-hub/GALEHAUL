from datetime import datetime, timedelta

import pytest
from django.core.cache import cache

from trips.services.cache import (
    ANALYSIS_CACHE,
    GEOCODE_CACHE,
    HEATMAP_CACHE,
    ROUTE_CACHE,
    WEATHER_CACHE,
)


@pytest.fixture(autouse=True)
def clear_caches():
    cache.clear()
    ANALYSIS_CACHE.clear()
    GEOCODE_CACHE.clear()
    ROUTE_CACHE.clear()
    WEATHER_CACHE.clear()
    HEATMAP_CACHE.clear()
    yield
    cache.clear()
    ANALYSIS_CACHE.clear()
    GEOCODE_CACHE.clear()
    ROUTE_CACHE.clear()
    WEATHER_CACHE.clear()
    HEATMAP_CACHE.clear()


@pytest.fixture
def departure_local() -> str:
    stamp = (datetime.now() + timedelta(days=1)).replace(
        hour=6, minute=0, second=0, microsecond=0
    )
    return stamp.isoformat(timespec="minutes")
