# Stack and Architecture

## 1. Stack

| Layer | Choice | Reason |
|---|---|---|
| Frontend | React 18 + TypeScript + Vite | Candidate strength; typed map/risk models |
| Map | MapLibre GL JS | Smooth vector map, GeoJSON routes, heatmap layer |
| Backend | Django 5 + Django REST Framework | Brief requirement |
| Runtime | Python 3.12, Gunicorn | Standard Render/Docker deploy |
| Routing + geocoding | Mapbox Directions + Geocoding | 3 long-haul alternatives |
| Weather | Open-Meteo Forecast API | Hourly wind/rain/snow, batched coordinates, no key |
| Cache | Django locmem, TTL + max entries | Single free instance, no DB |
| Rate limit | DRF throttling | Protect app and upstream quotas |
| Containers | Docker Compose for local; Dockerfile for Render | Candidate already uses Docker |
| Frontend host | Cloudflare Pages | Free, no sleep |
| Backend host | Render free web service | Free Django/Docker host |
| CI sanity | GitHub Actions: backend tests + frontend build | Cheap quality signal |

No Redux unless local state becomes unmanageable. Trip result lives in React state. Server is the source of truth for scoring.

## 2. Why this split

A single Render service that also serves the React build is simpler, but a sleeping API would also delay first paint. Cloudflare Pages keeps the shell, form, and map chrome instant. The analysis request may still wait on a cold API; the UI must show that honestly.

```
Browser
  ├─ Cloudflare Pages  → React static assets
  └─ Render            → Django API
                           ├─ Mapbox Geocoding
                           ├─ Mapbox Directions
                           └─ Open-Meteo
```

## 3. Runtime flow

1. User submits origin, destination, departure, load, interval.
2. Frontend validates locally, then `POST /api/v1/trips/analyze`.
3. Django validates again, builds a canonical request hash.
4. Cache hit → return stored analysis.
5. Cache miss:
   - Geocode origin and destination
   - Fetch routes
   - Build checkpoints and ETAs
   - Deduplicate weather sample points
   - Batch Open-Meteo
   - Score checkpoints and routes
   - Rank and recommend
6. Frontend draws routes immediately from the analysis payload.
7. Frontend requests `POST /api/v1/trips/heatmap` with corridor bbox + departure + load.
8. Slider indexes already-fetched hourly grids. No new route call.

## 4. Backend modules

```
backend/
  config/                 Django settings, urls, wsgi
  trips/
    api/                  views, serializers, throttles
    domain/
      risk.py             threshold + load rules  (pure)
      recommend.py        ranking                 (pure)
      checkpoints.py      polyline sampling + ETA (pure)
      units.py            conversions             (pure)
    services/
      geocoding.py
      routing.py
      weather.py
      cache.py
      analyze.py          orchestration
    tests/
```

Domain modules have **no HTTP, no Django ORM, no env reads**. That is what makes the 40% logic grade testable.

## 5. Frontend modules

```
frontend/src/
  api/client.ts
  types/trip.ts
  state/tripSession.ts
  components/
    TripForm.tsx
    RouteCards.tsx
    MapView.tsx
    CheckpointPanel.tsx
    HeatmapSlider.tsx
    StatusBanner.tsx
  map/
    routeLayers.ts
    heatmapLayer.ts
    riskColors.ts
```

Map rendering is isolated from form state. Slider changes update a paint property / GeoJSON hour slice only.

## 6. Data contracts

Canonical analysis response is defined in `06-API-CONTRACT.md`. Frontend never reimplements risk thresholds. If the UI needs a color, it uses the risk enum from the API.

## 7. Caching

| Key | TTL | Notes |
|---|---|---|
| Geocode normalized query | 24 h | Place names are stable |
| Route set for rounded coords | 6 h | Geometry rarely needs minute freshness |
| Weather at `(lat,lon rounded 2dp, hour)` | 30–60 min | Forecast models update slower than UI |
| Full analysis hash | 15–30 min | Idempotent repeat of same trip |
| Heatmap grid hash | 15–30 min | Slider must not refetch |

Rounding weather coordinates to 2 decimal places (~1 km) is enough for this product and collapses duplicate samples where routes overlap.

Cache is bounded (for example 256 analysis entries). Evict LRU. Never cache error responses as success.

## 8. Idempotency

`POST /analyze` is a read-like computation. Canonicalize:

- trimmed origin/destination
- departure truncated to minute, with timezone
- integer load
- interval enum

Hash that payload. Same hash returns the same body while cached. Clients may send `Idempotency-Key`; if present it must match the canonical hash or the server still keys on content, not on a random client string alone.

No write side effects exist, so retries are safe.

## 9. Concurrency and free-tier limits

One Render instance, 512 MB.

- Gunicorn workers: 2 max, threads modest
- Upstream timeout: 8–12 s each, analysis overall budget ~25 s
- Weather batch size: stay within URL length; chunk coordinates
- Do not spawn one HTTP call per checkpoint
- Heatmap grid capped so one slider session cannot exhaust Open-Meteo daily quota

If upstream 429s, return 503 with `retry_after` rather than partial fake weather.

## 10. Security

| Threat | Control |
|---|---|
| Secret leak | Mapbox secret/token for server routing stays in Render env. Frontend gets only public config. |
| XSS | React text binding; CSP header; no HTML from APIs |
| Injection | No SQL in v1. If a DB appears later, ORM/parameterized queries only |
| Abuse | IP throttle on analyze/heatmap; max input lengths; interval allow-list |
| SSRF | Server calls fixed Mapbox/Open-Meteo hosts only |
| CORS | Allow Cloudflare origin + local Vite origin |
| Clickjacking | `X-Frame-Options` / CSP `frame-ancestors` |
| Oversized geometry | Simplify polylines for display if needed; keep scoring on original samples |

This product has no login. CSRF is relevant only if cookie sessions are introduced. Prefer tokenless public API + CORS + throttle.

## 11. Observability

- `/api/health` returns `{status:"ok"}` without upstream calls
- Structured logs: request id, cache hit/miss, upstream latency, route count
- No weather payloads with precise user secrets; origins are not secrets but still avoid noisy logs

## 12. Local development

Docker Compose:

- `backend` on `:8000`
- `frontend` on `:5173` proxying `/api` to backend

`.env.example` lists `MAPBOX_TOKEN`, `DJANGO_SECRET_KEY`, `CORS_ALLOWED_ORIGINS`, `DJANGO_DEBUG`.

## 13. What “scalable enough” means here

This is an assessment app on free infrastructure. Scalability means:

- no per-checkpoint chatty I/O
- bounded memory
- cacheable pure analysis
- upstream quota awareness
- a path to Redis later without rewriting domain logic

It does **not** mean Kubernetes, PostGIS, or premature microservices.
