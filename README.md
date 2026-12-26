# Galehaul — Weather-Aware Truck Routing

Spotter AI Full Stack assessment: help a driver choose among route options using weather at ETA, load weight, and travel time.

Requirements live in `docs/`. Local analysis, map, and heatmap are implemented. Hosted URLs belong in this README after Render and Cloudflare Pages are live.

## Read in this order

1. [docs/00-PRD.md](docs/00-PRD.md) — requirements and scoring rules
2. [docs/01-DECISIONS-AND-ASSUMPTIONS.md](docs/01-DECISIONS-AND-ASSUMPTIONS.md) — closed ambiguities
3. [docs/02-STACK-AND-ARCHITECTURE.md](docs/02-STACK-AND-ARCHITECTURE.md) — stack, cache, security, hosting
4. [docs/03-MOSCOW-RICE-RISKS.md](docs/03-MOSCOW-RICE-RISKS.md) — scope cut and risks
5. [docs/04-USER-STORIES.md](docs/04-USER-STORIES.md) — INVEST stories and acceptance
6. [docs/05-USER-FLOWS-AND-SCENARIOS.md](docs/05-USER-FLOWS-AND-SCENARIOS.md) — E2E flows and QA scenarios
7. [docs/06-API-CONTRACT.md](docs/06-API-CONTRACT.md) — internal and external APIs
8. [docs/07-QA-ACCEPTANCE.md](docs/07-QA-ACCEPTANCE.md) — conformity and fitness checks
9. [docs/08-IMPLEMENTATION-PLAN.md](docs/08-IMPLEMENTATION-PLAN.md) — 4–5 hour build sequence

## Locked stack

- Frontend: React + TypeScript + MapLibre
- Backend: Django REST Framework
- Routing/geocoding: Mapbox (server-side token)
- Weather: Open-Meteo
- Hosting: Vercel full stack (recommended one-link deploy) or Cloudflare Pages + Render free

Django is required by the brief. Flask is not a substitute.

Heatmap: `POST /api/v1/trips/heatmap` with the route bounding box, `departure_utc`, and `load_lb`. The server pads the corridor by 25 miles and returns an aspect-aware grid for hours 0–48. The slider only indexes hours already fetched.

## Assumptions a reviewer should know

- Departure is origin-local time.
- Sampling interval is 10 / 25 / 50 miles. Default 25.
- Checkpoint risk is the worst of wind, rain, and snow after load rules.
- Load upgrades use strict greater-than. 30,000 lb and 40,000 lb do not trigger the next wind band.
- Ranking is fewest **No Travel** miles, then Severe, High, mile-weighted average risk, then duration. The PDF lists Severe first; No Travel is treated as worse than Severe so a route that is illegal for the load cannot win on Severe miles alone. See `docs/01-DECISIONS-AND-ASSUMPTIONS.md` B11.
- Mapbox driving is used because long US corridors need real alternatives. If Mapbox returns fewer than 3 routes, Galehaul draws only the real routes.
- Heatmap uses the same risk engine and the submitted load.
- Open-Meteo `rain` and `snowfall` are scored. Gusts are shown, not scored.

## Local setup

Python is invoked as `py` on this machine.

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe manage.py runserver
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

- Frontend: http://localhost:5173
- Health: http://127.0.0.1:8000/api/health

Copy `.env.example` to `backend/.env` and set `MAPBOX_TOKEN`. Without that token, analyze returns 503 instead of inventing routes.

```powershell
# backend/.env
MAPBOX_TOKEN=your_mapbox_token
```

Local Vite proxies `/api` to Django. Leave `VITE_API_BASE` empty.

Analyze:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/trips/analyze" -Method POST -ContentType "application/json" -Body '{"origin":"Chicago, IL","destination":"Denver, CO","departure_local":"2026-12-27T06:00","load_lb":35000,"interval_miles":25}'
```

## Hosted demo trips

Use these after the public URL is up. Weather is live, so colors change by day.

1. **Chicago, IL → Denver, CO**, tomorrow 06:00, **35,000 lb**, 25 miles. Long corridor, usually more than one Mapbox route.
2. **Buffalo, NY → Boston, MA**, **45,000 lb**. Use this when you need mixed risk bands and a load-sensitive wind case.
3. Rerun Chicago→Denver at **45,000 lb**. Wind in the 35–54 mph bands can change segment colors; rain-only Severe stays Severe.

## Deploy

Do not commit `.env` files.

### Push to GitHub manually (from this folder)

```powershell
cd "g:\Projects\spotter assesment"

# One-time: sign in (browser opens for device code)
& "${env:ProgramFiles}\GitHub CLI\gh.exe" auth login --hostname github.com --git-protocol https --web

# Create public repo and push (change USER if not your GitHub username)
& "${env:ProgramFiles}\GitHub CLI\gh.exe" repo create valynx-saas-hub --public --source=. --remote=origin --push

# If the repo already exists on GitHub and you only need to push:
# git remote add origin https://github.com/YOUR_USER/valynx-saas-hub.git
# git push -u origin main
```

Confirm `git status` does not list `backend/.env` before pushing. After code changes, `git add -A`, `git commit -m "..."`, `git push`.

### Option A — Vercel full stack (one URL)

1. Push the repo to GitHub.
2. [Vercel](https://vercel.com/) → **Add New Project** → import the repo.
3. Set **Root Directory** to `backend` (important).
4. Framework preset should detect **Django** (`manage.py`). `backend/vercel.json` sets:
   - install: Python deps + `npm ci` in `../frontend`
   - build: `python scripts/build_frontend.py` (Vite → `backend/static/spa/`, same-origin `/api`)
   - WSGI `maxDuration` 300s for long analyze calls
5. **Environment variables** (Production):
   - `DJANGO_DEBUG` = `false`
   - `DJANGO_SECRET_KEY` = long random string
   - `MAPBOX_TOKEN` = server token
6. Deploy. Open `https://<project>.vercel.app` — UI and API share one origin; leave `VITE_API_BASE` unset on build.
7. Smoke: `GET https://<project>.vercel.app/api/health` then Chicago → Denver in the UI.

Local production-style check:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
python scripts\build_frontend.py
$env:MAPBOX_TOKEN="your_token"
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000 (not Vite). For daily dev, keep using Vite on :5173 as in **Local setup**.

### Option B — Cloudflare Pages + Render (split hosts)

Accounts: GitHub, Render, Cloudflare.

#### 1. GitHub

Create a public repo from this folder. Confirm `backend/.env` is untracked.

#### 2. Render API

1. New Web Service from the GitHub repo.
2. Language: Docker. Plan: Free.
3. Root Directory: `backend`. Dockerfile path: `./Dockerfile`.
4. Health check path: `/api/health`.
5. Environment:
   - `DJANGO_DEBUG=false`
   - `DJANGO_SECRET_KEY` = a long random string
   - `MAPBOX_TOKEN` = the server token
   - `CORS_ALLOWED_ORIGINS` = the Pages origin, for example `https://galehaul.pages.dev`
6. Deploy. Confirm `https://<render-host>/api/health` returns `{"status":"ok","routing_configured":true}`.

`render.yaml` matches this service. Render injects `PORT` and `RENDER_EXTERNAL_HOSTNAME`. The Docker start command binds `0.0.0.0:$PORT`.

#### 3. Cloudflare Pages frontend

1. Connect the same GitHub repo.
2. Root directory: `frontend`.
3. Build command: `npm run build`. Output: `dist`.
4. Build environment: `VITE_API_BASE=https://<render-host>` with no trailing slash.
5. If the Vite build fails on Node version, set `NODE_VERSION=22`.
6. After the Pages URL exists, put that origin in Render `CORS_ALLOWED_ORIGINS` and redeploy the API if CORS was still the placeholder.

The browser calls Render directly. Cloudflare Pages `_redirects` cannot proxy an external API origin.

#### 4. Hosted smoke

1. Open the Pages URL in a private window.
2. If the banner says the analysis service is waking, wait up to a minute and retry.
3. Run Chicago → Denver. Confirm routes, recommendation, checkpoint inspect, and heatmap slider.
4. Scrub 0 → 48. Network panel should show no second `/analyze` and no second `/heatmap`.

## Free-tier limits

- Render free web services sleep after 15 minutes idle and can take about a minute to wake.
- One free Render service uses the monthly 750 instance-hour budget if it stays awake; sleep is expected.
- Analyze is throttled at 20 requests / minute / IP. Heatmap is 10 / minute / IP. Health is 60 / minute / IP.
- Cache is in-process memory. A sleep or redeploy clears it.
- Forecasts come from Open-Meteo. Heatmap covers 48 hours from departure. Checkpoints after the forecast horizon are Unknown, not Low.
- Mapbox token stays on the server. The frontend bundle must not contain `MAPBOX_TOKEN`.

## Loom notes (5–10 min)

Follow `docs/05-USER-FLOWS-AND-SCENARIOS.md` §7:

1. Problem in one sentence.
2. README assumptions, including No Travel ranking.
3. Chicago→Denver, 35,000 lb, 25 miles.
4. Recommendation reason from Severe / High / No Travel miles.
5. Checkpoint ETA weather.
6. Heatmap slider.
7. Load change or Buffalo→Boston if the first corridor is calm.
8. `pytest` boundary table.
9. Hosted URL and GitHub repo.

## Current status

Implemented locally:

- Wind / rain / snow bands and load upgrades
- Worst-condition checkpoint risk
- Route sampling, ETA interpolation, mile accounting
- Recommendation ranking, including No Travel
- `GET /api/health`
- Analyze, heatmap, suggest, cache, throttle
- Map console, checkpoint inspect, 0–48h slider
- Production bind to Render `PORT`
- Frontend `VITE_API_BASE` for Cloudflare Pages
- Vercel full-stack path (`backend/vercel.json`, SPA served from Django)

Not finished until accounts are connected:

- Public GitHub repo
- Hosted URL (Vercel or Pages + Render)
- Loom recording

## Original brief

See `assessment.pdf`.
