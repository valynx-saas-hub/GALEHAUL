# Implementation Plan (4–5 hours)

This plan starts **after** the requirements baseline. It assumes Mapbox and Render/Cloudflare accounts can be created quickly.

## Hour 0.0–0.5 — Skeleton
- Repo layout: `backend/`, `frontend/`, `docs/`, Docker
- Django + DRF health endpoint
- Vite React TS shell
- `.env.example`
- Domain modules stubbed with tests for risk bands

## Hour 0.5–1.5 — Risk engine first
- Implement wind/rain/snow bands
- Implement load upgrades
- Implement worst-condition merge
- Implement mile accounting + ranking
- Green the boundary table in `07-QA-ACCEPTANCE.md`

Do not start the map until these tests pass.

## Hour 1.5–2.5 — Real trip pipeline
- Mapbox geocode + directions
- Checkpoint sampler + ETA
- Open-Meteo batch client
- Analyze endpoint + cache + validation
- Fixture tests with recorded JSON, plus one live smoke

## Hour 2.5–3.5 — Map UI
- Form
- Route layers and risk colors
- Cards, recommendation reason
- Checkpoint inspect panel
- Loading/error/partial states

## Hour 3.5–4.3 — Heatmap
- Corridor grid endpoint
- MapLibre heatmap or circle layer
- 0–48 slider over prefetched hours
- Confirm slider causes no route refetch

## Hour 4.3–5.0 — Deploy and proof
- Cloudflare Pages frontend
- Render backend
- CORS + env
- Hosted demo trip
- README
- Loom notes

## If behind at hour 3.5
Ship map + cards first. Heatmap is Must, so drop Should items, not the slider. A simple circle-grid heatmap is acceptable if it is smooth and uses the same risk colors.

## If ahead
Add recommendation explanation polish, keep-alive, unknown-weather copy. Do not add auth or extra hazard models.

## Done means
Hosted analyze works for a real corridor, tests prove the rules, heatmap slider works, README tells the truth.
