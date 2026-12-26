# API Integration and Contract

## 1. External APIs

### 1.1 Mapbox Geocoding
- Purpose: origin/destination → coordinates + canonical label
- Server-side only
- Worldwide unless the client sends a 2-letter `country` filter
- Cache normalized query + country
- Requests send `language=en` and types `postcode,district,place,locality,neighborhood,address`
- Analyze rejects matches with relevance below 0.7 and rejects country/region-only hits
- `GET /api/v1/places/suggest?q=&country=` returns up to 5 autocomplete labels for the dropdown

### 1.2 Mapbox Directions
- Endpoint: `directions/v5/mapbox/driving/{origin};{destination}`
- Params: `alternatives=true`, `geometries=geojson`, `overview=full`, `steps=false`
- Returns primary + up to 2 alternatives
- Server-side only
- Timeout and 429 handling required

Why not OpenRouteService alternatives: hosted ORS limits alternative routing to **100 km**. That cannot satisfy long-haul “3 route options”.

### 1.3 Open-Meteo Forecast
- `GET https://api.open-meteo.com/v1/forecast`
- `hourly=wind_speed_10m,wind_gusts_10m,rain,snowfall`
- `wind_speed_unit=mph`
- `precipitation_unit=inch` where it applies; still convert snowfall explicitly if returned in cm
- `timezone=auto`
- `forecast_days` large enough to cover trip ETA, max 16
- Multiple coordinates in one request, chunked
- Attribution: “Weather data by Open-Meteo.com”

Hour selection: choose the hourly index whose timestamp is nearest checkpoint ETA.

## 2. Internal API

Base: `/api/v1`

### `GET /api/health`
No upstream calls.

```json
{ "status": "ok", "routing_configured": true }
```

### `POST /api/v1/trips/analyze`

Request:

```json
{
  "origin": "Chicago, IL",
  "destination": "Denver, CO",
  "origin_country": "us",
  "destination_country": "us",
  "departure_local": "2026-12-27T06:00:00",
  "load_lb": 35000,
  "interval_miles": 25
}
```

Validation:
- origin/destination: 2–120 chars after trim
- load_lb: integer 1..80000
- interval_miles: 10 | 25 | 50
- departure_local: ISO local datetime; must be within forecastable window (not more than 14 days ahead)

Success `200`:

```json
{
  "request_id": "…",
  "cache_hit": false,
  "resolved": {
    "origin": { "label": "Chicago, Illinois, United States", "lat": 41.88, "lon": -87.63, "timezone": "America/Chicago" },
    "destination": { "label": "Denver, Colorado, United States", "lat": 39.74, "lon": -104.99, "timezone": "America/Denver" }
  },
  "departure_utc": "2026-12-27T12:00:00Z",
  "interval_miles": 25,
  "load_lb": 35000,
  "route_count": 3,
  "recommendation": {
    "route_id": "route_2",
    "unsafe": false,
    "reason": "Fewest No Travel miles (0), then fewest Severe miles (12)."
  },
  "routes": [
    {
      "route_id": "route_1",
      "label": "Route A",
      "distance_miles": 1004.2,
      "duration_minutes": 905,
      "geometry": { "type": "LineString", "coordinates": [[-87.63, 41.88], ["..."]] },
      "summary": {
        "no_travel_miles": 0,
        "severe_miles": 40.1,
        "high_miles": 80.0,
        "moderate_miles": 200.0,
        "low_miles": 684.1,
        "unknown_miles": 0,
        "average_risk": 1.72,
        "max_risk": "Severe"
      },
      "checkpoints": [
        {
          "index": 0,
          "mile": 0,
          "lat": 41.88,
          "lon": -87.63,
          "eta_utc": "2026-12-27T12:00:00Z",
          "weather": {
            "wind_mph": 18.2,
            "gust_mph": 24.0,
            "rain_in_per_hr": 0.0,
            "snow_in_per_hr": 0.0,
            "source_hour_utc": "2026-12-27T12:00:00Z",
            "status": "ok"
          },
          "risk": {
            "wind": "Low",
            "rain": "Low",
            "snow": "Low",
            "overall": "Low"
          },
          "segment_miles": 25.0
        }
      ]
    }
  ]
}
```

Errors:

| Status | When |
|---|---|
| 400 | Validation |
| 422 | Geocode or no route |
| 429 | App throttle. Health, place suggest, and analyze use separate per-IP buckets. |
| 503 | Upstream failure or upstream throttle |

Error body:

```json
{
  "error": {
    "code": "geocode_failed",
    "message": "Could not find that origin.",
    "field": "origin"
  }
}
```

### `POST /api/v1/trips/heatmap`

Request:

```json
{
  "bbox": [-105.2, 38.9, -87.1, 42.4],
  "departure_utc": "2026-12-27T12:00:00Z",
  "load_lb": 35000,
  "hours": 48
}
```

Response:

```json
{
  "hours": [
    {
      "hour_offset": 0,
      "points": [
        { "lat": 41.5, "lon": -90.0, "risk": "Low", "wind_mph": 12.0, "rain_in_per_hr": 0.0, "snow_in_per_hr": 0.0 }
      ]
    }
  ]
}
```

Grid size is server-controlled. Client cannot request an unbounded point list.

## 3. Frontend config

`GET /api/v1/config` may return:

```json
{
  "map_style_url": "https://demotiles.maplibre.org/style.json",
  "attribution": [
    "Weather data by Open-Meteo.com",
    "Routing and geocoding by Mapbox",
    "© OpenStreetMap contributors"
  ]
}
```

No secret values.

## 4. Integration rules

- Browser never calls Mapbox Directions or Open-Meteo directly
- All scoring happens on the server
- Frontend may hold the last analysis in memory only
- Retries use the same body; server cache makes them cheap
- Timeouts surface as 503, not empty 200

## 5. Rate limits (initial)

| Endpoint | Limit |
|---|---|
| analyze | 20 / minute / IP |
| suggest | 40 / minute / IP |
| heatmap | 10 / minute / IP |
| health | 60 / minute / IP |

Tune after deploy. Limits exist to protect free upstream quotas.

## 6. Idempotency and caching headers

Analyze/heatmap responses include:

- `X-Request-Id`
- `X-Cache: HIT|MISS`

Bodies are deterministic for the same canonical input while cache is warm.
