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

## Decisions where the brief was open

| Question | Decision |
| --- | --- |
| Where does No Travel rank? | Below every route without it. If all routes have it, the app says "Do not depart". |
| Which level gets a value on a shared edge? | The higher one: 0.25 in/hr of rain is High. Exactly 1.00 rain or 3.0 snow stays Severe, because No Travel is written as ">". |
| What about gaps, such as 34.5 mph? | Each level runs up to the start of the next, so 34.5 is Moderate. |
| What are "Severe miles"? | Each checkpoint stands for the road halfway to its neighbors. Average risk is weighted by those miles. |
| How are levels averaged? | In equal steps from 0 (Low) to 4 (No Travel), because the brief gives no weights. Routes are ranked on the number, and the app shows the nearest level. |
| Wind or gusts? | Risk uses sustained wind. Gusts are shown for reference. |
| Do close results count as different? | Miles are compared as whole numbers and average risk to two decimals. |
| How big is the truck? | In the US, Canada and Mexico, a 53 ft trailer with an 80,000 lb gross limit. Elsewhere, a 16.5 m truck with a 40-tonne limit. The origin's country decides. |
| Which time zone? | Departure is local to the origin. Each ETA is local to its checkpoint. |

## Limits

- Trips can be anywhere TomTom has truck routes, and must end within the 15-day forecast. TomTom's truck data is less complete in some countries.
- ETAs are driving time only, without required rest breaks.
- Loads that would put the truck over its gross limit are routed at that limit. Permit routes are not checked.
- Units are mph, inches and pounds everywhere, to match the brief's rules.
- Long trips are sampled less often if the chosen interval would need over 350 forecasts. The app says when this happens.
- The heatmap grid gets coarser as trips get longer, so its colors can differ slightly from a checkpoint's. The checkpoint is the more precise one.
- This is a planning aid, not a replacement for official alerts.

## Deploy

**API on Render.** Create a Blueprint from this repository; `render.yaml` has the settings. Enter `TOMTOM_API_KEY`, and set `CORS_ALLOWED_ORIGINS` to the web app's address with no trailing slash. The free plan sleeps when idle, so the first request can take about a minute.

**Web app on Vercel.** Import the repository, set the root directory to `frontend`, and set `VITE_API_URL` to the Render address.

### Weather limits on shared hosts

Open-Meteo's free tier is for non-commercial use and allows 10,000 calls a day per IP address, where each location counts as one call. A trip uses about 300. Hosts like Render share IP addresses between customers, so the limit may already be used up by someone else.

To avoid that, deploy `deploy/open-meteo-worker.js` as a Cloudflare Worker:

1. Add a secret named `PROXY_TOKEN` to the Worker, with any long random value.
2. On Render, set `OPEN_METEO_PROXY_TOKEN` to the same value.
3. Set `OPEN_METEO_URL` to `https://<your-worker>.workers.dev/v1/forecast`.
