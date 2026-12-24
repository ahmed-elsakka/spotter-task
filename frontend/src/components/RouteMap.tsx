import {
  type CanvasSource,
  LngLatBounds,
  Map as MapLibre,
  type MapLayerMouseEvent,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { routeLine } from "../lib/api";
import { duration } from "../lib/format";
import { riskColor, riskLabel } from "../lib/risk";
import { CorridorRaster, type HeatLayer } from "../map/corridorRaster";
import {
  addRouteLayers,
  CHECKPOINT_LAYERS,
  highlightRoute,
  labelPoint,
  ROUTE_HIT_LAYER,
  setRouteData,
} from "../map/routeLayers";
import { loadStyle } from "../map/style";
import type { Corridor, Plan, Route } from "../types";
import { CheckpointDetails } from "./CheckpointDetails";

setWorkerUrl(workerUrl);

const CONTINENTAL_US: [[number, number], [number, number]] = [[-125, 24], [-66, 50]];

interface Props {
  plan: Plan | null;
  corridor: Corridor | null;
  hour: number;
  layer: HeatLayer;
  selectedId: string;
  onSelect: (id: string) => void;
  focused: number | null;
  onFocus: (index: number | null) => void;
}

export function RouteMap({ plan, corridor, hour, layer, selectedId, onSelect, focused, onFocus }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<MapLibre | null>(null);
  const [raster, setRaster] = useState<CorridorRaster | null>(null);
  const [popupNode] = useState(() => document.createElement("div"));
  const selected = plan?.routes.find((route) => route.id === selectedId);
  const checkpoint = focused === null ? undefined : selected?.checkpoints[focused];

  useEffect(() => {
    let created: MapLibre | undefined;
    let cancelled = false;
    loadStyle().then((style) => {
      if (cancelled) return;
      created = new MapLibre({
        container: container.current!,
        style,
        bounds: CONTINENTAL_US,
        dragRotate: false,
        pitchWithRotate: false,
        attributionControl: { compact: true, customAttribution: '<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>' },
      });
      const ready = created;
      ready.touchZoomRotate.disableRotation();
      ready.addControl(new NavigationControl({ showCompass: false }), "top-right");
      ready.on("load", () => {
        addRouteLayers(ready);
        setMap(ready);
      });
    });
    return () => {
      cancelled = true;
      created?.remove();
      setMap(null);
    };
  }, []);

  useEffect(() => {
    if (!map) return;
    const pointer = (cursor: string) => () => void (map.getCanvas().style.cursor = cursor);
    const click = (event: MapLayerMouseEvent) => {
      const hits = map.queryRenderedFeatures(event.point, { layers: [...CHECKPOINT_LAYERS, ROUTE_HIT_LAYER] });
      const { route, index } = hits[0].properties;
      onSelect(route);
      if (index !== undefined) onFocus(index);
    };
    const subscriptions = [
      map.on("click", [...CHECKPOINT_LAYERS, ROUTE_HIT_LAYER], click),
      map.on("mouseenter", ROUTE_HIT_LAYER, pointer("pointer")),
      map.on("mouseleave", ROUTE_HIT_LAYER, pointer("")),
    ];
    return () => subscriptions.forEach((subscription) => subscription.unsubscribe());
  }, [map, onSelect, onFocus]);

  useEffect(() => {
    if (!map || !plan) return;
    setRouteData(map, plan.routes);
    const bounds = new LngLatBounds();
    plan.routes.flatMap(routeLine).forEach((point) => bounds.extend(point));
    map.fitBounds(bounds, { padding: fitPadding(map), duration: 900 });

    const first = plan.routes[0].checkpoints[0];
    const last = plan.routes[0].checkpoints[plan.routes[0].checkpoints.length - 1];
    const markers = [
      new Marker({ element: endpoint("Start"), anchor: "bottom" }).setLngLat([first.lon, first.lat]),
      new Marker({ element: endpoint("End"), anchor: "bottom" }).setLngLat([last.lon, last.lat]),
    ];
    markers.forEach((marker) => marker.addTo(map));
    return () => markers.forEach((marker) => marker.remove());
  }, [map, plan]);

  useEffect(() => {
    if (!map || !plan || !selectedId) return;
    highlightRoute(map, selectedId);
    const markers = plan.routes.map((route) =>
      new Marker({ element: routeLabel(route, route.id === selectedId, onSelect), anchor: "bottom", offset: [0, -8] })
        .setLngLat(labelPoint(route, plan.routes))
        .addTo(map),
    );
    return () => markers.forEach((marker) => marker.remove());
  }, [map, plan, selectedId, onSelect]);

  useEffect(() => {
    if (!map || !plan || !corridor) return;
    const next = new CorridorRaster(corridor, plan.rules, plan.routes.map(routeLine));
    map.addSource("heat", { type: "canvas", canvas: next.canvas, coordinates: next.corners, animate: false });
    map.addLayer(
      { id: "heat", type: "raster", source: "heat", paint: { "raster-opacity": 0.8, "raster-fade-duration": 0 } },
      "routes-other-casing",
    );
    setRaster(next);
    return () => {
      setRaster(null);
      if (!map.getLayer("heat")) return; // the map itself is gone
      map.removeLayer("heat");
      map.removeSource("heat");
    };
  }, [map, plan, corridor]);

  useEffect(() => {
    if (!map || !raster) return;
    raster.draw(hour, layer);
    // A paused canvas source uploads its pixels once per play/pause pair.
    const source = map.getSource("heat") as CanvasSource | undefined;
    source?.play();
    source?.pause();
  }, [map, raster, hour, layer]);

  useEffect(() => {
    if (!map || !checkpoint) return;
    const popup = new Popup({ offset: 12, maxWidth: "260px", focusAfterOpen: false })
      .setLngLat([checkpoint.lon, checkpoint.lat])
      .setDOMContent(popupNode)
      .addTo(map);
    const closed = popup.on("close", () => onFocus(null));
    if (!map.getBounds().contains(popup.getLngLat())) map.panTo(popup.getLngLat());
    return () => {
      closed.unsubscribe();
      popup.remove();
    };
  }, [map, checkpoint, popupNode, onFocus]);

  return (
    <>
      <div ref={container} className="map" />
      {checkpoint && createPortal(<CheckpointDetails checkpoint={checkpoint} />, popupNode)}
    </>
  );
}

/** Leaves room for the forecast bar at the bottom, unless the map is too small for it. */
function fitPadding(map: MapLibre) {
  const { clientWidth, clientHeight } = map.getContainer();
  const side = clientWidth < 600 ? 30 : 70;
  return { top: 70, left: side, right: side, bottom: clientHeight > 500 ? 210 : 40 };
}

function endpoint(text: string) {
  const element = document.createElement("div");
  element.className = "endpoint";
  element.textContent = text;
  return element;
}

function routeLabel(route: Route, selected: boolean, onSelect: (id: string) => void) {
  const element = document.createElement("button");
  element.className = "route-label";
  element.setAttribute("aria-pressed", String(selected));
  element.setAttribute(
    "aria-label",
    `Route ${route.id}, ${duration(route.duration_s)}, worst risk ${riskLabel[route.worst_risk]}`,
  );
  const id = document.createElement("strong");
  id.textContent = route.id;
  const dot = document.createElement("i");
  dot.style.background = riskColor[route.worst_risk];
  element.append(id, duration(route.duration_s), dot, riskLabel[route.worst_risk]);
  element.addEventListener("click", (event) => {
    event.stopPropagation();
    onSelect(route.id);
  });
  return element;
}
