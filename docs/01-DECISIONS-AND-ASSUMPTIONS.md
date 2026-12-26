# Decisions and Assumptions

These are locked for implementation. Changing one requires updating the PRD, stories, and tests together.

## A. Requirement conflicts

### A1. Django is mandatory
The brief says **React + Django**. The candidate’s daily stack is React + Flask. Flask would be a requirement miss.

**Decision:** Django REST API + React. Flask is not used.

### A2. Time box
Spotter allows 16 hours. Candidate target is 4–5 hours of build after this baseline.

**Decision:** implement Must only. Should items only if Must is green with time left. Could/Won’t stay out.

### A3. Free hosting with acceptable reviewer latency
Render free web services sleep after 15 minutes and can take ~1 minute to wake. Two free services would also burn the 750 hour monthly cap if kept warm.

**Decision:**
- Frontend: Cloudflare Pages (static, no sleep, free bandwidth)
- Backend: one Render free Docker/web service
- Document cold start in README
- Optional keep-alive ping to `/api/health` every 10 minutes, one service only
- No free Postgres (30-day expiry, unnecessary)

## B. Ambiguities closed

### B1. “Sample weather every 10 / 25 / 50 miles”
**Decision:** user-selectable interval. Default **25**. Allowed values only `{10, 25, 50}`.

### B2. Combining wind, rain, snow
**Decision:** worst condition wins after load rules.

### B3. Threshold gaps and overlaps
**Decision:** contiguous bands in the PRD. Wind `34.9` is Moderate, `35` is High. Rain `0.25` is High. Rain `1.00` is Severe. Rain `1.01` is No Travel. Snow follows the same pattern.

### B4. Sustained wind vs gusts
**Decision:** score **sustained** `wind_speed_10m` in mph. Show gusts in checkpoint details only.

### B5. Rain vs precipitation
**Decision:** score Open-Meteo `rain` for the rain table. Score `snowfall` for the snow table. Do not score total `precipitation` as rain.

### B6. Units
**Decision:** request `wind_speed_unit=mph`. Convert snowfall to **inches/hour**. Convert rain to **inches/hour**. Load is integer pounds.

### B7. Load meaning
**Decision:** gross vehicle weight in pounds, matching 30,000 / 40,000 thresholds.

### B8. Exact threshold loads
**Decision:** upgrades use strict `>`. 30,000 lb does not trigger the 45–54 rule. 40,000 lb does not trigger the 35–44 rule.

### B9. Rain/snow + heavy load
**Decision:** load does not change rain or snow bands. The brief only modifies wind.

### B10. Severe miles / High miles
**Decision:** checkpoint-owned segments as defined in the PRD.

### B11. No Travel missing from ranking
**Decision:** rank No Travel miles first. Unsafe trips remain comparable rather than crashing or hiding routes.

### B12. Average risk
**Decision:** mile-weighted mean of `{Low:1, Moderate:2, High:3, Severe:4, No Travel:5}`.

### B13. Fewer than 3 routes
**Decision:** never invent geometry. Return 1–3 real routes. UI states the count.

### B14. Truck-legal routing
**Decision:** request Mapbox `mapbox/driving` with **`exclude=ferry`**. Impossible overland trips (for example Cairo → Iceland) return **422 `no_route`**, not a weather **No Travel** score. Weather **No Travel** is only for threshold violations along a real overland path. HGV lane restrictions remain Should, not Must.

### B15. Alternative routes on long trips
OpenRouteService hosted API **forbids alternative routes beyond 100 km**. Chicago→Denver and similar assessment demos would fail.

**Decision:** Mapbox Directions with `alternatives=true` is the routing provider. It can return the primary route plus up to two alternatives, which matches “3 route options” on long US corridors.

Fallback if Mapbox returns fewer than 3: keep the real routes. Do not call ORS alternatives for long trips.

### B16. Heatmap variable and corridor
**Decision:**
- Heatmap value = combined risk using the same engine, with the **user’s load**
- Corridor = bounding box of all returned route geometries, padded by ~25 miles
- Grid resolution chosen for performance: target ~8×8 to 12×12 points, not one point per pixel
- Slider hours = 0..48 relative to **departure time**, hourly
- Heatmap fetch is independent of checkpoint scoring and happens after routes render

### B17. Forecast horizon
Open-Meteo free forecast covers up to 16 days. Heatmap UI is 48 hours. A checkpoint may still fall after hour 48 of the trip.

**Decision:** score checkpoints with the forecast hour nearest ETA, up to the API horizon. If ETA is beyond available forecast, mark weather `unknown` and risk `Unknown`. Unknown does not count as Low. Unknown miles are excluded from average risk and reported in the summary.

### B18. Timezone
**Decision:** interpret departure as local time at the **origin**. Store/compare in timezone-aware ISO-8601. Display checkpoint ETAs in the checkpoint’s local timezone when the weather API returns it; otherwise origin timezone.

### B19. Identical origin and destination
**Decision:** reject with 400.

### B20. Sampling includes ends
**Decision:** always include mile 0 and the final mile, even if the last gap is shorter than the interval.

### B21. Database
**Decision:** no application database for v1. Analysis is a pure function of inputs + upstream data. Cache is in-process memory with TTL and max entries. This avoids SQLite wipe-on-restart and free Postgres expiry.

### B22. Persistence of user trips
**Decision:** none. Refreshing the page clears the last result unless the client keeps it in memory.

## C. Explicit assumptions

1. Geography is worldwide wherever a driving route exists. Units stay mph, inches/hour, and pounds because those are the brief’s units. Demo trips may still use Chicago→Denver.
2. Geocoding returns WGS84 coordinates.
3. Routing durations are good enough ETAs; live traffic is not required.
4. One analysis request is one user action, not a live-updating trip.
5. Concurrent evaluator traffic is small; correctness and quota protection matter more than horizontal scale.
6. Open-Meteo free tier is acceptable for a non-commercial hiring assessment, with attribution.
7. A public Mapbox token restricted by URL is acceptable in the frontend for map tiles if MapLibre+OSM is not used. Prefer keeping secret routing tokens on the server.
8. The evaluator will test at least one long corridor and at least one load near 30k/40k.

## D. Decision log

| ID | Decision | Why |
|---|---|---|
| D1 | Django, not Flask | Brief |
| D2 | Mapbox Directions | 3 routes on trips >100 km |
| D3 | Open-Meteo | Free hourly rain/snow/wind, multi-coordinate |
| D4 | MapLibre GL | Smooth map/heatmap without locking UI to a paid SDK |
| D5 | Cloudflare Pages + Render | Free, frontend stays fast |
| D6 | No DB | Nothing to persist; free DB tiers are traps |
| D7 | Worst-condition checkpoint risk | Only coherent reading of three tables |
| D8 | No Travel ranked first | Otherwise recommendation can prefer an illegal route |
| D9 | Default 25 mile sampling | Balance of brief’s three intervals |
| D10 | Server-side risk engine | 40% of grade; must be testable without the UI |
