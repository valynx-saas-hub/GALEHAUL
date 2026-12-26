# User Stories

Stories follow INVEST: Independent, Negotiable, Valuable, Estimable, Small, Testable.

Actors:

- **Driver** — primary user
- **Evaluator** — Spotter reviewer
- **System** — routing/weather orchestration

---

## US-01 Enter trip inputs
**As a** driver **I want** to enter origin, destination, departure, and load **so that** the analysis matches my actual trip.

**INVEST:** I yes · N labels/layout · V core · E 0.4h · S yes · T form rules

**Acceptance**
- Form has origin, destination, departure datetime, load lb, interval
- Interval defaults to 25 and only allows 10/25/50
- Submit disabled until required fields are present
- Load must be a positive integer ≤ 80,000
- Departure cannot be empty

---

## US-02 Geocode places
**As a** driver **I want** place names resolved to coordinates **so that** I do not type latitude and longitude.

**Acceptance**
- “Chicago, IL” and “Denver, CO” resolve
- Nonsense text returns a field-level error
- Ambiguous short strings use the top geocoder hit and show the resolved label
- Coordinates never appear as the only confirmation; resolved place label is shown

---

## US-03 Generate route options
**As a** driver **I want** up to three route options **so that** I can compare corridors.

**Acceptance**
- A long US trip such as Chicago→Denver returns more than one route when Mapbox provides alternatives
- Each route has distance, duration, and geometry
- If only 1 or 2 routes exist, UI says how many were found
- No synthetic straight-line route is drawn

---

## US-04 Sample checkpoints by ETA
**As a** driver **I want** weather sampled along the route at my arrival time **so that** I see conditions I will actually meet.

**Acceptance**
- Checkpoints exist at origin, every N miles, and destination
- ETA increases with distance
- A 10-hour trip does not use departure-hour weather for the destination
- Changing interval changes checkpoint count in the expected direction

---

## US-05 Classify weather risk
**As a** driver **I want** each checkpoint classified **so that** I can see Low through No Travel.

**Acceptance**
- Wind 24.9 mph → Low; 25 → Moderate; 35 → High; 45 → Severe; 55 → No Travel
- Rain 0.09 → Low; 0.10 → Moderate; 0.25 → High; 0.50 → Severe; 1.00 → Severe; 1.01 → No Travel
- Snow 0.49 → Low; 0.5 → Moderate; 1.0 → High; 2.0 → Severe; 3.0 → Severe; 3.1 → No Travel
- Combined risk equals the worst classified condition

---

## US-06 Apply load rules
**As a** driver **I want** heavy loads to change wind risk **so that** a 45 mph wind is treated differently at 28,000 lb and 35,000 lb.

**Acceptance**
- 50 mph and 28,000 lb → Severe
- 50 mph and 30,000 lb → Severe
- 50 mph and 30,001 lb → No Travel
- 40 mph and 40,000 lb → High
- 40 mph and 40,001 lb → Severe
- 56 mph and 10,000 lb → No Travel
- Rain Severe stays Severe regardless of load

---

## US-07 Recommend a route
**As a** driver **I want** one recommended route **so that** I do not have to rank the options myself.

**Acceptance**
- Route with fewer No Travel miles wins even if longer
- If No Travel miles tie, fewer Severe miles wins
- Then fewer High miles
- Then lower mile-weighted average risk
- Then shorter duration
- UI names the winning rule in one sentence
- If all routes have No Travel miles, recommendation is marked unsafe

---

## US-08 Inspect the map
**As a** driver **I want** all routes and checkpoints on a map **so that** I can see where risk sits.

**Acceptance**
- All returned routes are visible together
- Recommended route is emphasized
- Segments or checkpoints use the shared risk colors
- Clicking a checkpoint shows ETA, wind, rain, snow, gusts if present, and risk
- Route cards show distance, duration, risk-mile totals, and recommendation badge

---

## US-09 Scrub corridor heatmap
**As a** driver **I want** a 0–48 hour heatmap slider **so that** I can see how corridor weather evolves after departure.

**Acceptance**
- Heatmap covers the corridor of the returned routes
- Slider has hourly steps from departure through +48h
- Moving the slider does not resubmit the trip form
- Moving the slider does not refetch routes
- First heatmap load may lag route draw; route comparison remains usable meanwhile

---

## US-10 Recover from failure
**As a** driver **I want** clear errors **so that** I can correct the trip or retry.

**Acceptance**
- Geocode miss, routing failure, weather failure, and validation failure are distinct
- Retry repeats the same request safely
- Previous successful map is not replaced by a blank crash
- Rate-limit response tells the user to wait

---

## US-11 Trust a hosted demo
**As an** evaluator **I want** a public URL and README **so that** I can grade without local setup.

**Acceptance**
- Hosted frontend loads over HTTPS
- One documented demo trip works end to end
- README lists assumptions, env vars, and free-tier limits
- Attribution for weather and map/routing data is visible
- No API secret is present in the JS bundle except an optional URL-restricted public map token

---

## US-12 Change load and see the rules fire
**As an** evaluator **I want** load changes to affect only the specified wind cases **so that** I can verify the brief.

**Acceptance**
- Re-running the same corridor at 28k, 35k, and 45k can change recommendation or segment colors when wind is in the 35–54 mph bands
- Rain-only Severe is unchanged by load

---

## Story map (release slice)

| Step | Stories |
|---|---|
| Plan | US-01, US-02 |
| Compare | US-03, US-04, US-05, US-06, US-07 |
| Understand | US-08, US-09 |
| Operate | US-10, US-11, US-12 |
