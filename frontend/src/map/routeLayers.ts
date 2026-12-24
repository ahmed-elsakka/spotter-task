import type { Feature, FeatureCollection } from "geojson";
import type { ExpressionSpecification, FilterSpecification, GeoJSONSource, Map as MapLibre } from "maplibre-gl";
import { routeLine } from "../lib/api";
import { shortClock } from "../lib/format";
import { RISKS } from "../lib/risk";
import type { LngLat, Route } from "../types";
import { firstLabelLayer } from "./style";

export const CHECKPOINT_LAYERS = ["checkpoints", "checkpoints-other"];
export const ROUTE_HIT_LAYER = "routes-hit";

const INK = "#10272f";
const byRisk = [
  "match",
  ["get", "risk"],
  ...RISKS.flatMap(({ key, color }) => [key, color]),
  "#888888",
] as unknown as ExpressionSpecification;
const width = (far: number, near: number): ExpressionSpecification => [
  "interpolate", ["linear"], ["zoom"], 4, far, 10, near,
];
const collection = (features: Feature[]): FeatureCollection => ({
  type: "FeatureCollection",
  features,
});

export function addRouteLayers(map: MapLibre) {
  const beneathLabels = firstLabelLayer(map);
  map.addSource("routes", { type: "geojson", data: collection([]) });
  map.addSource("checkpoints", { type: "geojson", data: collection([]) });

  const line = (id: string, color: ExpressionSpecification | string, size: ExpressionSpecification, opacity = 1) =>
    map.addLayer(
      {
        id,
        type: "line",
        source: "routes",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": color, "line-width": size, "line-opacity": opacity },
      },
      beneathLabels,
    );
  line("routes-other-casing", "#ffffff", width(5, 8));
  line("routes-other", byRisk, width(2.5, 4.5));
  line("routes-casing", INK, width(8, 12));
  line("routes-selected", byRisk, width(4.5, 7.5));
  line(ROUTE_HIT_LAYER, "#000000", width(18, 22), 0);

  map.addLayer({
    id: "checkpoints-other",
    type: "circle",
    source: "checkpoints",
    paint: {
      "circle-radius": width(2, 4),
      "circle-color": byRisk,
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 1,
    },
  });
  map.addLayer({
    id: "checkpoints",
    type: "circle",
    source: "checkpoints",
    paint: {
      "circle-radius": width(4, 8),
      "circle-color": byRisk,
      "circle-stroke-color": INK,
      "circle-stroke-width": 1.5,
    },
  });
  if (map.getStyle().glyphs) {
    map.addLayer({
      id: "checkpoint-times",
      type: "symbol",
      source: "checkpoints",
      layout: {
        "text-field": ["get", "time"],
        "text-font": ["Noto Sans Regular"],
        "text-size": 12,
        "text-offset": [0, 1],
        "text-anchor": "top",
        "text-padding": 6,
      },
      paint: { "text-color": INK, "text-halo-color": "#ffffff", "text-halo-width": 1.8 },
    });
  }
}

export function setRouteData(map: MapLibre, routes: Route[]) {
  (map.getSource("routes") as GeoJSONSource).setData(
    collection(
      routes.flatMap((route) =>
        route.segments.map(({ risk, coordinates }) => ({
          type: "Feature" as const,
          properties: { route: route.id, risk },
          geometry: { type: "LineString" as const, coordinates },
        })),
      ),
    ),
  );
  (map.getSource("checkpoints") as GeoJSONSource).setData(
    collection(
      routes.flatMap((route) =>
        route.checkpoints.map((c, index) => ({
          type: "Feature" as const,
          properties: { route: route.id, index, risk: c.risk, time: shortClock(c.eta, c.timezone) },
          geometry: { type: "Point" as const, coordinates: [c.lon, c.lat] },
        })),
      ),
    ),
  );
}

export function highlightRoute(map: MapLibre, id: string) {
  const selected: FilterSpecification = ["==", ["get", "route"], id];
  const others: FilterSpecification = ["!=", ["get", "route"], id];
  for (const layer of ["routes-casing", "routes-selected", "checkpoints", "checkpoint-times"])
    if (map.getLayer(layer)) map.setFilter(layer, selected);
  for (const layer of ["routes-other-casing", "routes-other", "checkpoints-other"]) map.setFilter(layer, others);
}

/** Where to put a route's label: its point farthest from every other route. */
export function labelPoint(route: Route, routes: Route[]): LngLat {
  const own = route.checkpoints.slice(1, -1);
  const others = routes.filter((r) => r !== route).flatMap(routeLine);
  if (!own.length || !others.length) {
    const middle = route.checkpoints[Math.floor(route.checkpoints.length / 2)];
    return [middle.lon, middle.lat];
  }
  const step = Math.ceil(others.length / 400);
  const sample = others.filter((_, i) => i % step === 0);
  const clearance = own.map((c) => Math.min(...sample.map(([lon, lat]) => Math.hypot(lon - c.lon, lat - c.lat))));
  const best = own[clearance.indexOf(Math.max(...clearance))];
  return [best.lon, best.lat];
}
