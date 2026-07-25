# ELD Trip Planner

Given a **current location**, **pickup**, **dropoff**, and **hours already used**
in the 70 hr / 8 day cycle, this app produces:

1. A **map** of the driving route with every mandated stop plotted (pickup,
   dropoff, fuel, 30-minute breaks, 10-hour rests).
2. One or more **FMCSA Driver's Daily Log** sheets, drawn as a 24-hour graph
   grid with duty-status lines, remarks, and per-status totals summing to 24.

Property-carrying driver · 70 hr / 8 day cycle · no adverse driving conditions.

---

## Architecture

```
React SPA (Vite + TS + Tailwind)  ──POST /api/trips/──►  Django 5 + DRF
  TripForm · RouteMap (Leaflet)   ◄──────JSON──────────   services/routing.py
  StopTimeline · LogSheet (SVG)                            services/hos.py  ← core
  SummaryCards · AssumptionsPanel                          services/logsheet.py
                                                           services/planner.py
```

The **scheduler is the product**: [`backend/trips/services/hos.py`](backend/trips/services/hos.py)
is a pure function that imports nothing from Django and is unit-tested
exhaustively. One synchronous request computes the whole plan in well under a
second — no Celery, no Redis, no websockets.

### Routing providers (behind one interface)
1. **OpenRouteService** — used when `ORS_API_KEY` is set.
2. **Nominatim + OSRM** demo servers — keyless fallback (the default locally).
3. **Geodesic estimate** — offline last resort so a demo never hard-fails.

---

## Run locally

### Backend (port 8000)
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

### Frontend (port 5173)
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. The frontend reads `VITE_API_BASE` (defaults to
`http://127.0.0.1:8000`).

### Tests
```bash
# Scheduler unit + property tests (pure Python, no DB/HTTP) — the highest-value tests
python backend/trips/tests/test_hos.py

# DRF integration tests (routing mocked)
cd backend && python manage.py test trips.tests.test_api
```

---

## HOS rules encoded (49 CFR Part 395)

| Rule | Cite | Behaviour |
|------|------|-----------|
| 11-hour driving limit | § 395.3(a)(3) | Max 11 h driving after 10 h off; resets only on a 10-hour break. |
| 14-hour window | § 395.3(a)(2) | No driving after the 14th consecutive hour once work begins. Breaks/meals **do not** pause this clock. |
| 30-minute break | § 395.3(a)(3)(ii) | Required after 8 cumulative driving hours; one consecutive 30-min block. |
| 70 hr / 8 day | § 395.3(b) | No driving once 70 on-duty hours accumulate. |
| 34-hour restart | § 395.3(c) | 34+ consecutive hours off resets the weekly total. |
| Log grid + remarks | § 395.8 | Four duty rows, 24-hour grid, city noted at each change, totals = 24. |

**The two mistakes most submissions make**, both avoided here and asserted by
tests: (1) pausing the 14-hour window during a break — it does not pause; and
(2) treating the 30-minute break as resetting the 11-hour driving limit — it
resets only the 8-hour break counter. See `insert_required_rest` in
[`hos.py`](backend/trips/services/hos.py); the **order** of its four checks is
the correctness-critical part of the system.

---

## Assumptions (also surfaced in the UI's Assumptions panel)

| Assumption | Justification |
|------------|---------------|
| Fuel stop = 30 min, logged On Duty (not driving) | Matches the FMCSA worked example (a truck-stop fuel is a half hour on duty). |
| 30-minute break logged Off Duty | Standard, and strictly better for the weekly cycle. It still burns the 14-h window. |
| 10-hour rest logged Sleeper Berth | Realistic for a long-haul property carrier; split-sleeper is a non-goal. |
| Average speed derived per leg from the routing duration | More defensible than a hardcoded 55 mph; falls back to 55 mph. |
| A 30-min non-driving stop (e.g. fuel) satisfies the § 395.3(a)(3)(ii) break | Explicitly permitted; a fuel stop coinciding with a due break does double duty. |
| Weekly cycle accumulates from the seed value; no mid-trip roll-off | The app never collects prior 8-day totals, so a true rolling window is not computable. A 34-hour restart is offered when the cycle binds. |
| All times are in the trip's start timezone | § 395.8 requires the home-terminal time base regardless of zones crossed. |

---

## Explicit non-goals

Split sleeper berth (§ 395.1(g)), adverse-driving exception, short-haul
exceptions, authentication/driver accounts, live ELD telemetry, and true
rolling 8-day recalculation are deliberately excluded — see the design doc.

---

## Deploy

- **Backend** → Render / Railway with Gunicorn (`render.yaml` / `Procfile`
  included). Set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `CORS_ALLOWED_ORIGINS`
  (your Vercel origin) or `CORS_ALLOW_ALL=1`, and optionally `ORS_API_KEY` /
  `DATABASE_URL` (managed Postgres).
- **Frontend** → Vercel (`vercel.json` included). Set `VITE_API_BASE` to the
  deployed backend URL. Do **not** run Django as Vercel serverless functions.

## API contract

`POST /api/trips/` → `201` with `{id, summary, route, stops, log_days, assumptions}`.
`GET /api/trips/{id}/` rehydrates a saved plan (shareable URLs).
`GET /api/geocode/?q=` typeahead. `GET /api/health/` keeps the dyno warm.
Errors use one shape: `{"error": {"code", "message", "field"}}`.
