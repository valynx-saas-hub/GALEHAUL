# QA Plan and Acceptance

Quality here means **conformity to requirements** and **fitness for use**.

## 1. Test layers

| Layer | What | Gate |
|---|---|---|
| Unit | risk, load, ranking, units, sampling, ETA | Must pass before UI polish |
| API | validation, error codes, cache hit, throttle | Must |
| Integration | mocked Mapbox/Open-Meteo fixtures | Must |
| Hosted E2E | demo trip on public URL | Must before Loom |
| Visual/UX | map, slider, states, mobile width | Must for the 40% UI grade |

Live upstream tests are allowed as a smoke check. They are not the only proof, because weather changes.

## 2. Conformity checklist

- [ ] Stack is React + Django
- [ ] Inputs match the brief
- [ ] Up to 3 routes from a routing API
- [ ] Sampling intervals 10/25/50 exist
- [ ] Weather uses checkpoint ETA
- [ ] Wind/rain/snow tables implemented
- [ ] Three load rules implemented
- [ ] Recommendation order implemented, with No Travel documented
- [ ] Map shows routes, checkpoints, risk, ETAs, summaries
- [ ] Heatmap + 0–48h slider
- [ ] GitHub + hosted app + Loom-ready README

## 3. Fitness checklist

- [ ] Driver can identify the recommended route immediately
- [ ] Risk colors match legend
- [ ] Checkpoint details explain the score
- [ ] Slider is interactive without full reload
- [ ] Errors are specific
- [ ] Cold start is acknowledged
- [ ] Page works at ~1280px and ~390px widths

## 4. Boundary test table

These values are fixtures, not live weather.

| wind | rain | snow | load | expected overall |
|---|---|---|---|---|
| 24.9 | 0 | 0 | 20000 | Low |
| 25 | 0 | 0 | 20000 | Moderate |
| 35 | 0 | 0 | 20000 | High |
| 40 | 0 | 0 | 40000 | High |
| 40 | 0 | 0 | 40001 | Severe |
| 45 | 0 | 0 | 30000 | Severe |
| 45 | 0 | 0 | 30001 | No Travel |
| 55 | 0 | 0 | 10000 | No Travel |
| 10 | 0.25 | 0 | 20000 | High |
| 10 | 1.00 | 0 | 20000 | Severe |
| 10 | 1.01 | 0 | 20000 | No Travel |
| 10 | 0 | 3.0 | 20000 | Severe |
| 10 | 0 | 3.01 | 20000 | No Travel |
| 10 | 0.10 | 0.5 | 20000 | Moderate |
| 36 | 0.30 | 0 | 41000 | Severe |

## 5. Security / abuse checks

- [ ] Place name `<img src=x onerror=alert(1)>` renders as text
- [ ] Analyze rejects oversized strings
- [ ] Burst traffic receives 429
- [ ] JS bundle does not contain `MAPBOX_TOKEN` if that token is secret; public token is URL-restricted
- [ ] CORS rejects unknown browser origins in production
- [ ] Health does not call Mapbox or Open-Meteo

## 6. Performance checks

- [ ] Analyze does not issue one weather HTTP call per checkpoint
- [ ] Repeat analyze is a cache hit
- [ ] Heatmap slider produces no network after first heatmap load
- [ ] Long route remains pannable

## 7. Exit criteria

Ship when:

1. Unit boundary table is green
2. Hosted demo trip works
3. Must stories pass
4. README assumptions match behavior
5. No known Must defect is deferred

Do not ship with hardcoded demo-only routing.
