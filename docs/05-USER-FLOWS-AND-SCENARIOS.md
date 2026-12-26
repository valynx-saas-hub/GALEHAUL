# User Flows, Cases, and Scenarios

## 1. Happy path E2E

1. Driver opens the hosted app.
2. Map shell and form are visible. Last result is empty.
3. Driver enters:
   - Origin: Chicago, IL
   - Destination: Denver, CO
   - Departure: tomorrow 06:00 origin local
   - Load: 35,000 lb
   - Interval: 25 miles
4. Driver submits.
5. UI shows analysis progress: geocoding → routing → weather → scoring.
6. Three routes appear on the map with cards.
7. One card is marked Recommended, with a one-line reason.
8. Driver clicks a Severe checkpoint and reads ETA + wind/rain/snow.
9. Heatmap arrives and the slider starts at hour 0 (departure).
10. Driver scrubs to +12h. Corridor colors change. Routes stay put.
11. Driver changes load to 45,000 lb and resubmits.
12. Wind-sensitive segments and possibly the recommendation change.

## 2. Alternate flows

### A1. Short trip with one route
Origin and destination 8 miles apart. System returns one route, samples origin and destination, and states that alternatives were unavailable.

### A2. Interval change
Driver reruns the same trip at 10 miles. Checkpoint density increases. Recommendation may change if a short Severe pocket was skipped at 50 miles. That is expected and documented.

### A3. Cache hit
Driver resubmits identical inputs within TTL. Response returns faster. Map redraws the same recommendation.

### A4. Cold API
Evaluator opens the site after idle. Frontend loads. First analyze shows “Waking analysis service” rather than a hung spinner with no copy.

## 3. Error flows

| Case | Trigger | System behavior |
|---|---|---|
| E1 | Empty origin | Client blocks submit; server would 400 |
| E2 | Ungeocodable origin | 422, origin field error |
| E3 | Origin equals destination after geocode | 400 |
| E4 | Mapbox timeout | 503, retry allowed |
| E5 | Open-Meteo 429 | 503 with retry hint; no fake Low weather |
| E6 | Departure missing timezone handling | Server interprets origin local; client sends local datetime + origin once known, or naive local plus later bind |
| E7 | Load 0 or negative | 400 |
| E8 | Interval 15 | 400 |
| E9 | App throttle exceeded | 429 |

## 4. Edge cases

| ID | Case | Expected |
|---|---|---|
| C1 | Wind exactly 25 / 35 / 45 / 55 | Moderate / High / Severe / No Travel |
| C2 | Load exactly 30,000 with 50 mph | Severe, not No Travel |
| C3 | Load 30,001 with 50 mph | No Travel |
| C4 | Rain 1.00 and snow 0 | Severe |
| C5 | Rain 0 and snow 3.1 | No Travel |
| C6 | Overlapping routes | Weather samples deduped; scores still per route |
| C7 | Checkpoint ETA 02:10 | Uses nearest forecast hour, document nearest-hour rule |
| C8 | Trip longer than 48h | Checkpoints still scored from forecast horizon; heatmap remains 0–48 from departure |
| C9 | Destination forecast unknown | Destination risk Unknown; summary warns |
| C10 | Route distance < interval | Origin + destination only |
| C11 | Antipodal / non-US nonsense | Error or no route; no crash |
| C12 | Special characters in place name | Treated as text; no HTML execution |

## 5. QA scenarios for the 40% logic grade

### S1. Pure wind ladder
Feed the risk engine synthetic checkpoints. Assert every band and both load upgrades. No HTTP.

### S2. Worst-condition merge
Wind Low, rain High, snow Moderate → High.

### S3. Ranking
Construct three route summaries:

- A: 0 NT, 40 Severe, 10 High, avg 3.1, 18h
- B: 0 NT, 12 Severe, 30 High, avg 2.8, 20h
- C: 5 NT, 0 Severe, 0 High, avg 1.5, 17h

Winner is B.

### S4. Average-risk tie break
Same NT/Severe/High miles, different averages, then duration.

### S5. Sampling geometry
Known polyline of ~100 miles. Interval 25 → checkpoints near 0, 25, 50, 75, 100.

### S6. ETA
Duration 4h, checkpoint at 50% distance → ETA ≈ departure + 2h, within interpolation tolerance.

## 6. QA scenarios for the 40% UI grade

### U1. Map completeness
All routes, recommended emphasis, checkpoint click, card ETAs.

### U2. Slider smoothness
Scrub 0→48→0. No full-page reload. No route refetch in network panel.

### U3. Concurrent feel
Pan the map while heatmap is loading. UI stays interactive.

### U4. Narrow viewport
Form stacks above map. Cards remain readable. Slider usable.

## 7. Demo script for Loom (6–8 min)

1. Problem in one sentence
2. Show form and assumptions in README for 20 seconds
3. Run Chicago→Denver, 35,000 lb, 25 miles
4. Explain recommendation using Severe/High miles
5. Click a risky checkpoint and show ETA weather
6. Scrub heatmap
7. Change load to 45,000 and rerun if wind is in range; otherwise use a windy corridor found during testing
8. Show tests for thresholds
9. Show hosted URL and repo

## 8. Definition of done for a scenario

A scenario is done when:

- Steps are executable on the hosted app or in unit tests
- Expected result is observable
- Failure is distinguishable from success
- No hardcoded city pair is required for the engine to function
