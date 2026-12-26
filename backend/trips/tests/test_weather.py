from datetime import datetime, timezone

from trips.services.weather import (
    HourlyWeather,
    LocationForecast,
    _parse_location,
    weather_at_eta,
)


def test_weather_at_eta_uses_nearest_local_hour_not_departure_hour():
    forecast = LocationForecast(
        lat=41.88,
        lon=-87.63,
        timezone="America/Chicago",
        hours=(
            HourlyWeather(datetime(2026, 12, 27, 6, 0), 10, 12, 0, 0),
            HourlyWeather(datetime(2026, 12, 27, 16, 0), 40, 48, 0, 0),
        ),
    )
    # 16:10 Chicago = 22:10 UTC
    eta = datetime(2026, 12, 27, 22, 10, tzinfo=timezone.utc)
    weather = weather_at_eta(forecast, eta)
    assert weather.status == "ok"
    assert weather.wind_mph == 40


def test_weather_beyond_forecast_is_unknown():
    forecast = LocationForecast(
        lat=41.88,
        lon=-87.63,
        timezone="America/Chicago",
        hours=(HourlyWeather(datetime(2026, 12, 27, 6, 0), 10, 12, 0, 0),),
    )
    eta = datetime(2026, 12, 29, 22, 0, tzinfo=timezone.utc)
    weather = weather_at_eta(forecast, eta)
    assert weather.status == "unknown"
    assert weather.wind_mph is None


def test_unix_hours_match_utc_across_local_clock():
    utc_hour = datetime(2026, 12, 27, 22, 0, tzinfo=timezone.utc)
    forecast = LocationForecast(
        lat=41.88,
        lon=-87.63,
        timezone="America/Chicago",
        hours=(
            HourlyWeather(
                datetime(2026, 12, 27, 16, 0),
                40,
                48,
                0,
                0,
                utc_time=utc_hour,
            ),
        ),
    )
    eta = datetime(2026, 12, 27, 22, 10, tzinfo=timezone.utc)
    weather = weather_at_eta(forecast, eta)
    assert weather.status == "ok"
    assert weather.wind_mph == 40
    assert weather.source_hour_utc == utc_hour


def test_parse_location_reads_open_meteo_unixtime():
    stamp = int(datetime(2026, 12, 27, 22, 0, tzinfo=timezone.utc).timestamp())
    forecast = _parse_location(
        (41.88, -87.63),
        {
            "timezone": "America/Chicago",
            "hourly": {
                "time": [stamp],
                "wind_speed_10m": [18.5],
                "wind_gusts_10m": [22.0],
                "rain": [0.0],
                "snowfall": [0.12],
            },
        },
    )
    assert forecast.hours[0].utc_time == datetime(2026, 12, 27, 22, 0, tzinfo=timezone.utc)
    assert forecast.hours[0].local_time == datetime(2026, 12, 27, 16, 0)
    assert forecast.hours[0].snow_in_per_hr == 0.12
