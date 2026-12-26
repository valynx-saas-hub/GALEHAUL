import pytest

from trips.domain.units import cm_to_inches, meters_to_miles, mm_to_inches


def test_metric_conversions_used_by_weather_and_routing():
    assert cm_to_inches(2.54) == pytest.approx(1.0)
    assert mm_to_inches(25.4) == pytest.approx(1.0)
    assert meters_to_miles(1609.344) == pytest.approx(1.0)
