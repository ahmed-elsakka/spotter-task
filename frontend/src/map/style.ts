import type { Map as MapLibre, StyleSpecification } from "maplibre-gl";

const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";

/** Without a basemap the routes are still worth showing, so fall back to a plain background. */
const BLANK: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#e9edec" } }],
};

export async function loadStyle(): Promise<StyleSpecification> {
  try {
    const response = await fetch(STYLE_URL, { signal: AbortSignal.timeout(8000) });
    return response.ok ? await response.json() : BLANK;
  } catch {
    return BLANK;
  }
}

/** The first label layer. Weather and routes go beneath it so that place names stay readable. */
export const firstLabelLayer = (map: MapLibre) =>
  map.getStyle().layers.find((layer) => layer.type === "symbol")?.id;
