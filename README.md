# Weather-aware truck routing

Compares three truck routes by the weather the truck will meet at each point, its load weight and its travel time, then recommends one.

**Stack:** Django REST Framework, React with TypeScript, MapLibre GL, TomTom (routing and place search), Open-Meteo (weather).

## Run it locally

You need Python 3.10+ and Node 22+.

**API**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # Windows: copy .env.example .env
python manage.py runserver
```

Put a free [TomTom key](https://developer.tomtom.com) in `backend/.env` as `TOMTOM_API_KEY`. To try the app without a key, set `DATA_MODE=demo`: routes and weather are then invented, and the app says so.

**Web app**, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

**Tests**

```bash
cd backend && pytest && ruff check .
cd frontend && npm test && npm run build
```

## How it works

The origin and destination can be searched by name or picked on the map. A picked point is named with TomTom's reverse geocoding, and must be on land near a road.

1. **Routes** (`route_options.py`). TomTom is asked for truck routes with alternatives, using the size and gross weight of a standard tractor-trailer for the origin's country. Routes that overlap another by 90% or take over 1.5 times as long as the fastest are dropped. If fewer than three remain, the app asks for routes through an area on each side of the fastest one. If there still aren't three, it says so.
2. **Checkpoints** (`checkpoints.py`). Each route is sampled every 10, 25 or 50 miles, plus the destination. ETAs come from TomTom's time and distance progress along the route, not from an average speed.
3. **Weather** (`providers/open_meteo.py`). Each checkpoint uses the forecast for the hour the truck arrives.
4. **Risk** (`risk.py`). A checkpoint takes the worst level of wind, rain and snow, after the load rules.
5. **Recommendation** (`recommendation.py`). Routes are ranked by the brief's order, and the app names the criterion that decided it.
6. **Heatmap** (`corridor.py`, `corridorRaster.ts`). The API returns 49 hours of forecasts for a grid around the routes. The browser interpolates them onto a canvas, so moving the slider makes no requests.

The rules live only in `risk.py`. The API sends the thresholds for the current load to the browser, which uses them to color the heatmap.
