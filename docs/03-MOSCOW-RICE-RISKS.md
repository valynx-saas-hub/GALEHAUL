# MoSCoW, RICE, and Risk Register

Time box for build: **4–5 hours** after this baseline. MoSCoW is the cut line. RICE is used only to order leftover Should work.

## 1. MoSCoW

### Must

- Trip form: origin, destination, departure, load
- Geocoding with clear failures
- Up to 3 real routes
- Sampling interval 10/25/50, default 25
- ETA-based weather at checkpoints
- Risk tables + load rules + worst-condition merge
- Recommendation ranking including No Travel
- Map of all routes, checkpoints, risk colors, ETAs, summaries
- Corridor heatmap + 0–48h slider
- Unit tests for risk, load, ranking, sampling
- README assumptions + hosted deploy + Loom
- Caching, server validation, API throttle, secrets in env
- Attribution

### Should

- Recommendation explanation text (“Route B wins: 0 No Travel miles, 12 Severe miles vs 40”)
- Gusts shown as detail, not score
- Keep-alive against Render sleep
- Polyline simplification for long routes
- Unknown-weather handling when ETA exceeds forecast
- Distinct empty/partial/error states
- Keyboard-accessible form and cards

### Could

- driving-hgv / truck profile if a free long-haul alternative provider is proven
- Via-waypoint fallback when only 1–2 routes return
- Shareable analysis URL
- Dark/light map style toggle

### Won’t (this assessment)

- Auth, saved trips, admin
- Live traffic scoring
- Custom routing engine
- Fog/ice/visibility scoring
- Turn-by-turn
- Paid Mapbox/Open-Meteo plans
- Multi-stop
- Native apps

## 2. RICE for Should items

Scale: Reach 1–5, Impact 1–5, Confidence 0.5–1.0, Effort in hours.

| Item | R | I | C | E | RICE | Do if Must done? |
|---|---|---|---|---|---|---|
| Recommendation explanation | 5 | 5 | 0.9 | 0.3 | 75.0 | Yes |
| Error/empty/partial states | 5 | 4 | 0.9 | 0.4 | 45.0 | Yes |
| Unknown forecast handling | 4 | 4 | 0.8 | 0.4 | 32.0 | Yes |
| Keep-alive ping | 4 | 3 | 0.7 | 0.2 | 42.0 | Yes |
| Gusts in checkpoint panel | 3 | 2 | 0.9 | 0.2 | 27.0 | If cheap |
| Polyline simplify | 3 | 3 | 0.7 | 0.4 | 15.8 | If map janks |
| Truck profile | 3 | 3 | 0.4 | 1.5 | 2.4 | No, unless already free |
| Via-point extra routes | 3 | 3 | 0.4 | 1.2 | 3.0 | No |
| Shareable URL | 2 | 2 | 0.6 | 0.8 | 3.0 | No |

Must work is not RICE-scored. It is mandatory.

## 3. Risk register

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | Using Flask fails the brief | High if ignored | High | Django API | Eng |
| R2 | ORS alternatives fail on trips >100 km | High if ORS chosen | High | Mapbox alternatives | Eng |
| R3 | Per-checkpoint weather calls exhaust quota and feel slow | High | High | Batch + dedupe + cache | Eng |
| R4 | Render cold start during review | High | Medium | Health keep-alive; README note; UI waking state | Eng |
| R5 | Free Postgres expires / SQLite wiped | Medium | High | No DB | Eng |
| R6 | Threshold off-by-one at 25/35/45/55 and rain 0.25/0.50/1.00 | High | High | Pure unit tests on boundaries | QA |
| R7 | Load 30,000 vs 30,001 mishandled | Medium | High | Tests for `>` vs `>=` | QA |
| R8 | Heatmap slider refetches and janks | Medium | High | Prefetch 48h grid; client hour index | Eng |
| R9 | Mapbox token leaked with unrestricted URL | Medium | High | Server-side directions; URL-restrict public token | Eng |
| R10 | Fewer than 3 routes on short trips | High | Medium | Show actual count | Product |
| R11 | Open-Meteo shared-IP throttle on Render | Medium | High | Cache, batch, 503 on 429 | Eng |
| R12 | Snow units wrong (cm vs inch) | Medium | High | Conversion tests | QA |
| R13 | Departure timezone ignored | Medium | High | Origin-local interpretation | Eng |
| R14 | Invented fake third route | Low | High | Forbidden by AC | QA |
| R15 | 4–5h overrun into polish | High | Medium | MoSCoW freeze | PO |
| R16 | XSS via place names rendered as HTML | Low | High | Text nodes only | Eng |
| R17 | Unbounded cache OOM on 512 MB | Medium | High | LRU cap | Eng |
| R18 | Evaluator tests load rules and sees no change | Medium | High | Demo script uses 28k/35k/45k | QA |
| R19 | No Travel route recommended because ranking omitted it | High if brief copied blindly | High | Rank No Travel first | Product |
| R20 | Hosted frontend cannot reach API (CORS/env) | Medium | High | Deploy checklist | Eng |

## 4. Quality bar a strict reviewer will apply

QA conformity:

- Every Must FR is demonstrably present
- Risk numbers can be recomputed by hand from checkpoint weather
- Recommendation order matches the locked ranking

QA fitness for use:

- A driver can tell which route to take in under 10 seconds after results load
- Risk is visible on the map, not only in a table
- Slider feels like a forecast scrubber, not a form resubmit
- Failures say what to fix

HR / hiring lens:

- Repo looks intentional: domain tests, env example, no secrets, no tutorial leftovers
- Loom shows a real trip, a load-rule change, and the heatmap
- Candidate can explain every assumption

## 5. Cut policy during the 4–5 hour build

If time is gone:

1. Drop Could
2. Drop truck profile and via-points
3. Keep Must map + heatmap even if styling is plain
4. Never drop risk tests to buy UI decoration
5. Never hardcode a demo route as the only working path
