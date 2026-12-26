# Product Requirements Document
## Weather-Aware Truck Routing

| Field | Value |
|---|---|
| Product | Weather-Aware Truck Routing |
| Source brief | Spotter AI Full Stack assessment (`xMtadz.pdf`) |
| Hiring constraint | Max 4 days / 16 work hours; candidate target 4–5 focused hours |
| Evaluation | 40% routing/weather/risk logic · 40% UI/map/heatmap · 15% code quality · 5% docs/walkthrough |
| Status | Requirements baseline for implementation |

This document is the contract between product, engineering, and QA. If the brief is silent, the locked decision in `01-DECISIONS-AND-ASSUMPTIONS.md` wins. Extra features that do not improve correctness or the map experience are out of scope.

---

## 1. Problem

A truck driver needs to choose among a small set of real driving routes using **weather at the time the truck will actually be at each point**, plus **load weight** and **travel time**. Current weather at departure is not enough. A faster route that crosses a severe wind or ice corridor is the wrong recommendation.

## 2. Goal

Deliver a hosted React + Django application that:

1. Accepts origin, destination, departure date/time, and load weight.
2. Produces up to three distinct driving routes.
3. Samples forecast weather along each route at a chosen mile interval, using ETA at each checkpoint.
4. Classifies each checkpoint with the published wind / rain / snow / load rules.
5. Recommends one route using the published ranking, with documented handling of No Travel.
6. Shows routes, checkpoints, risk, ETAs, and summaries on a map.
7. Shows a corridor weather heatmap with a 0–48 hour slider.

## 3. Primary user

**Truck driver / dispatcher** planning a trip between two places with a driving route. They need a fast, readable answer: which route is safest, where the risk is, and when the truck will hit it.

Secondary reviewer: Spotter evaluator opening the hosted URL, reading the README, and watching a 5–10 minute Loom.

## 4. Success criteria

The product is successful when an evaluator can:

- Enter a real US origin/destination, departure, and load.
- See three route options when the routing API can provide them.
- Inspect checkpoints whose weather matches **arrival time**, not “now”.
- Change load across 30,000 lb and 40,000 lb and see wind-driven risk change exactly as specified.
- See a recommended route whose ranking can be explained from Severe miles, High miles, average risk, and duration.
- Drag the 0–48h heatmap slider without the map hitching.
- Reproduce the same analysis for the same inputs without a second expensive upstream fan-out when cache is warm.

## 5. In scope

- Geocoding of origin and destination
- Three route options from a third-party routing API
- Checkpoint sampling at 10 / 25 / 50 miles
- ETA interpolation along each route
- Risk engine implementing the brief’s tables and load rules
- Recommendation engine
- Map with all routes, risk coloring, checkpoints, ETAs, summaries
- Corridor heatmap + 0–48h slider
- Input validation, error states, loading states
- Caching, rate limiting, secret handling, attribution
- Dockerized deploy, public GitHub repo, hosted URL, Loom

## 6. Out of scope

- Building a routing engine
- User accounts, saved trips, payments
- Live GPS tracking
- Turn-by-turn navigation
- Live traffic as a scoring input
- Extra weather hazards not in the brief (fog, ice pellets, visibility) as score inputs
- Native mobile apps
- Multi-stop routing
- Paid hosting or paid API plans

## 7. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | User can enter origin and destination as place names or addresses | Must |
| FR-02 | User can enter departure date and time | Must |
| FR-03 | User can enter load weight in pounds | Must |
| FR-04 | System geocodes origin and destination or returns a clear error | Must |
| FR-05 | System requests up to 3 driving routes | Must |
| FR-06 | User can choose sampling interval 10, 25, or 50 miles; default 25 | Must |
| FR-07 | System places checkpoints along each route, including origin and destination | Must |
| FR-08 | Each checkpoint has distance-from-origin, ETA, and local arrival clock time | Must |
| FR-09 | Weather at a checkpoint is the forecast for the hour nearest that ETA | Must |
| FR-10 | Wind, rain, and snow are classified with the brief’s thresholds | Must |
| FR-11 | Checkpoint risk is the worst of wind, rain, and snow after load rules | Must |
| FR-12 | Load rules modify wind outcomes exactly as specified | Must |
| FR-13 | Route summary includes distance, duration, risk-mile buckets, average risk, No Travel flag | Must |
| FR-14 | System recommends one route using the locked ranking | Must |
| FR-15 | UI shows why the route was recommended | Must |
| FR-16 | Map draws all returned routes, colored by checkpoint/segment risk | Must |
| FR-17 | User can inspect a checkpoint: ETA, weather, per-condition risk, overall risk | Must |
| FR-18 | Heatmap covers the trip corridor for hours 0–48 from departure | Must |
| FR-19 | Slider changes heatmap hour without recomputing routes | Must |
| FR-20 | If fewer than 3 routes exist, show the routes returned and say so | Must |
| FR-21 | Invalid, ungeocodable, identical, or impossible trips fail with actionable errors | Must |
| FR-22 | Same analysis request is idempotent and cacheable | Must |
| FR-23 | Upstream API keys never ship to the browser except a public map token if required | Must |

## 8. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Hosted for $0. No credit-card-only production dependency. |
| NFR-02 | Map interaction stays smooth: pan/zoom and slider must not refetch routes. |
| NFR-03 | First analysis of a typical US corridor should complete without sequential per-checkpoint weather calls. |
| NFR-04 | Weather and geocode results are cached with TTL. |
| NFR-05 | Application API is rate-limited per IP. |
| NFR-06 | Inputs are validated server-side. User-provided strings are never interpolated into queries unsafely. |
| NFR-07 | React default escaping is preserved. No `dangerouslySetInnerHTML` for API text. |
| NFR-08 | No N+1 upstream pattern: one routing call, batched weather, cached repeats. |
| NFR-09 | Single free backend instance must not keep unbounded in-memory trip payloads. LRU + TTL. |
| NFR-10 | Health endpoint for deploy checks and optional keep-alive. |
| NFR-11 | README documents assumptions, setup, env vars, and known free-tier limits. |
| NFR-12 | Open-Meteo and map/routing attribution visible in the UI. |

## 9. Business rules (authoritative)

### 9.1 Weather thresholds

Use contiguous bands. A value equal to a published boundary belongs to the **worse** band when the brief overlaps, and to the band that starts at that number when the brief uses `25–34` style ranges.

**Wind (sustained, mph)**

| Band | Rule |
|---|---|
| Low | `< 25` |
| Moderate | `>= 25` and `< 35` |
| High | `>= 35` and `< 45` |
| Severe | `>= 45` and `< 55` |
| No Travel | `>= 55` |

**Rain (in/hr)** — use Open-Meteo `rain`, not total precipitation.

| Band | Rule |
|---|---|
| Low | `< 0.10` |
| Moderate | `>= 0.10` and `< 0.25` |
| High | `>= 0.25` and `< 0.50` |
| Severe | `>= 0.50` and `<= 1.00` |
| No Travel | `> 1.00` |

**Snow (in/hr)** — convert Open-Meteo snowfall to inches/hour.

| Band | Rule |
|---|---|
| Low | `< 0.5` |
| Moderate | `>= 0.5` and `< 1.0` |
| High | `>= 1.0` and `< 2.0` |
| Severe | `>= 2.0` and `<= 3.0` |
| No Travel | `> 3.0` |

### 9.2 Load rules

Applied after the wind band, and only to wind:

- Wind `>= 55` → No Travel for any load
- Wind `>= 45` and `< 55` and load `> 30,000` → No Travel
- Wind `>= 35` and `< 45` and load `> 40,000` → Severe
- Load `== 30,000` or `== 40,000` does **not** trigger the upgrade (`>` in the brief)

### 9.3 Checkpoint risk

`checkpoint_risk = max(wind_after_load, rain, snow)` using order:

`Low < Moderate < High < Severe < No Travel`

### 9.4 Miles accounting

Each checkpoint owns the segment from itself to the next checkpoint. The last checkpoint owns a zero-length terminal point and does not double-count miles. Route totals use these segment lengths.

### 9.5 Recommendation ranking

The brief lists Severe, High, average risk, then time. No Travel is omitted and is treated as worse than Severe:

1. Fewest **No Travel** miles
2. Fewest **Severe** miles
3. Fewest **High** miles
4. Lowest **mile-weighted average risk** (`Low=1 … No Travel=5`)
5. Shortest duration

If every route has No Travel miles, still recommend the least-bad route and mark the trip **unsafe**.

## 10. UX principles

- One screen: form, map, route cards, heatmap slider.
- Recommended route is visually primary; other routes remain visible.
- Risk colors are consistent across map, cards, and heatmap: Low / Moderate / High / Severe / No Travel.
- Numbers a driver can use: miles, hours, mph, in/hr, lb, local ETA.
- No decorative animation that delays map readiness.
- Empty, loading, partial, and error states are designed, not afterthoughts.

## 11. Release definition

A release is acceptable when:

- All Must stories in `04-USER-STORIES.md` pass their acceptance criteria
- Hosted URL works from a cold browser
- README + Loom explain assumptions and the recommendation
- No secret is committed
- Risk engine has unit tests for thresholds, boundaries, and load upgrades

## 12. Open items that were closed by decision

See `01-DECISIONS-AND-ASSUMPTIONS.md`. The brief’s silences are not left for implementation-time guessing.
