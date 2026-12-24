import type { Condition, Corridor, LngLat, Rules } from "../types";
import { RISKS } from "../lib/risk";

export type HeatLayer = "risk" | Condition;

const LONG_SIDE = 420; // canvas pixels; the GPU smooths it to screen size
const STEPS = 64; // color steps per risk level
const LEVELS = RISKS.length;
const MILES_PER_DEGREE = 69;

/**
 * Place a value on a continuous 0-5 scale where each whole number is the start of a risk level:
 * 1 is the first Moderate value, 2 the first High value, and so on.
 */
export function riskScore(value: number, bounds: number[]) {
  let level = 0;
  while (level < bounds.length && value >= bounds[level]) level++;
  const from = level ? bounds[level - 1] : 0;
  // No Travel has no upper bound: reuse the width of the level below it.
  const to = level < bounds.length ? bounds[level] : from + (from - bounds[0]) / 3;
  return level + Math.min(0.999, Math.max(0, (value - from) / (to - from || 1)));
}

const mercatorY = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
const latitude = (y: number) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90;

/** RGBA for every score step. Each level keeps its own color and blends only near its end. */
function buildPalette() {
  const rgb = RISKS.map(({ color }) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16)));
  const palette = new Uint8ClampedArray(LEVELS * STEPS * 4);
  for (let i = 0; i < LEVELS * STEPS; i++) {
    const level = Math.floor(i / STEPS);
    const within = (i % STEPS) / STEPS;
    const next = Math.min(level + 1, LEVELS - 1);
    const blend = Math.max(0, (within - 0.75) / 0.25) * 0.6;
    for (let c = 0; c < 3; c++) palette[i * 4 + c] = rgb[level][c] * (1 - blend) + rgb[next][c] * blend;
    palette[i * 4 + 3] = level === 0 ? 40 + 60 * within : 185;
  }
  return palette;
}

/**
 * Paints the corridor forecast for any moment between 0 and 48 hours onto a canvas.
 *
 * Everything that depends only on position (which nodes surround a pixel, and how close it is to a
 * route) is worked out once, so a frame is a single pass over the visible pixels.
 */
export class CorridorRaster {
  readonly canvas = document.createElement("canvas");
  readonly corners: [LngLat, LngLat, LngLat, LngLat];

  private readonly context: CanvasRenderingContext2D;
  private readonly image: ImageData;
  private readonly palette = buildPalette();
  private readonly pixels: Uint32Array;
  private readonly fade: Uint8Array;
  private readonly nodes: Uint16Array; // four per pixel
  private readonly weights: Float32Array; // four per pixel
  private readonly now: Record<Condition, Float32Array>;

  constructor(
    private readonly corridor: Corridor,
    private readonly rules: Rules,
    paths: LngLat[][],
  ) {
    const { grid } = corridor;
    const lons = paths.flat().map((p) => p[0]);
    const lats = paths.flat().map((p) => p[1]);
    const middle = (Math.min(...lats) + Math.max(...lats)) / 2;
    const padLat = grid.half_width_miles / MILES_PER_DEGREE;
    const padLon = padLat / Math.cos((middle * Math.PI) / 180);
    const [west, east] = [Math.min(...lons) - padLon, Math.max(...lons) + padLon];
    const [south, north] = [Math.min(...lats) - padLat, Math.max(...lats) + padLat];
    this.corners = [[west, north], [east, north], [east, south], [west, south]];

    const top = mercatorY(north);
    const height = top - mercatorY(south);
    const width = ((east - west) * Math.PI) / 180;
    const scale = LONG_SIDE / Math.max(width, height);
    this.canvas.width = Math.max(2, Math.round(width * scale));
    this.canvas.height = Math.max(2, Math.round(height * scale));
    this.context = this.canvas.getContext("2d", { willReadFrequently: true })!;

    const radius = (padLon * Math.PI) / 180 * scale;
    const mask = this.corridorMask(paths, radius, (lon, lat) => [
      (((lon - west) * Math.PI) / 180) * scale,
      (top - mercatorY(lat)) * scale,
    ]);

    const lookup = new Map(grid.index.map((position, node) => [position, node]));
    const pixels: number[] = [];
    const fade: number[] = [];
    const nodes: number[] = [];
    const weights: number[] = [];
    for (let y = 0; y < this.canvas.height; y++) {
      const row = (latitude(top - (y + 0.5) / scale) - grid.lat0) / grid.d_lat;
      for (let x = 0; x < this.canvas.width; x++) {
        const pixel = y * this.canvas.width + x;
        if (!mask[pixel]) continue;
        const col = (west + ((x + 0.5) / scale) * (180 / Math.PI) - grid.lon0) / grid.d_lon;
        const corners = surroundingNodes(row, col, grid.cols, lookup);
        if (!corners) continue;
        pixels.push(pixel);
        fade.push(mask[pixel]);
        nodes.push(...corners.nodes);
        weights.push(...corners.weights);
      }
    }
    this.pixels = Uint32Array.from(pixels);
    this.fade = Uint8Array.from(fade);
    this.nodes = Uint16Array.from(nodes);
    this.weights = Float32Array.from(weights);
    this.image = this.context.createImageData(this.canvas.width, this.canvas.height);
    const count = grid.index.length;
    this.now = {
      wind: new Float32Array(count),
      rain: new Float32Array(count),
      snow: new Float32Array(count),
    };
  }

  draw(hour: number, layer: HeatLayer) {
    const conditions: Condition[] = layer === "risk" ? ["wind", "rain", "snow"] : [layer];
    for (const condition of conditions) this.setMoment(condition, hour);
    const fields = conditions.map((c) => ({ values: this.now[c], bounds: this.rules[c] }));
    const { pixels, fade, nodes, weights, palette } = this;
    const data = this.image.data;
    for (let i = 0; i < pixels.length; i++) {
      const k = i * 4;
      let score = 0;
      for (const { values, bounds } of fields) {
        const value =
          values[nodes[k]] * weights[k] +
          values[nodes[k + 1]] * weights[k + 1] +
          values[nodes[k + 2]] * weights[k + 2] +
          values[nodes[k + 3]] * weights[k + 3];
        const s = riskScore(value, bounds);
        if (s > score) score = s;
      }
      const color = Math.floor(score * STEPS) * 4;
      const target = pixels[i] * 4;
      data[target] = palette[color];
      data[target + 1] = palette[color + 1];
      data[target + 2] = palette[color + 2];
      data[target + 3] = (palette[color + 3] * fade[i]) / 255;
    }
    this.context.putImageData(this.image, 0, 0);
  }

  /** Blend the two nearest hours, so that dragging the slider moves smoothly. */
  private setMoment(condition: Condition, hour: number) {
    const last = this.corridor.hours - 1;
    const from = Math.min(Math.floor(hour), last);
    const to = Math.min(from + 1, last);
    const share = hour - from;
    this.corridor[condition].forEach((series, node) => {
      this.now[condition][node] = series[from] * (1 - share) + series[to] * share;
    });
  }

  /** 255 near a route, fading to 0 at the corridor's edge. Drawn as ever narrower strokes. */
  private corridorMask(
    paths: LngLat[][],
    radius: number,
    project: (lon: number, lat: number) => [number, number],
  ) {
    const { context, canvas } = this;
    const lines = paths.map((path) => {
      const line = new Path2D();
      path.forEach(([lon, lat], i) => (i ? line.lineTo(...project(lon, lat)) : line.moveTo(...project(lon, lat))));
      return line;
    });
    context.lineCap = context.lineJoin = "round";
    const rings = 20;
    for (let ring = 1; ring <= rings; ring++) {
      const red = Math.round((255 * ring) / rings);
      context.strokeStyle = `rgb(${red},0,0)`;
      context.lineWidth = 2 * radius * (1 - (0.5 * (ring - 1)) / rings);
      lines.forEach((line) => context.stroke(line));
    }
    const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
    context.clearRect(0, 0, canvas.width, canvas.height);
    return Uint8Array.from({ length: data.length / 4 }, (_, i) => (data[i * 4] * data[i * 4 + 3]) / 255);
  }
}

/** Bilinear weights, shared out again when some of the four nodes have no forecast. */
export function surroundingNodes(row: number, col: number, cols: number, lookup: Map<number, number>) {
  const [r, c] = [Math.floor(row), Math.floor(col)];
  const [dr, dc] = [row - r, col - c];
  const nodes = [0, 0, 0, 0];
  const weights = [0, 0, 0, 0];
  let total = 0;
  for (let i = 0; i < 4; i++) {
    const [down, right] = [i >> 1, i & 1];
    const node = lookup.get((r + down) * cols + c + right);
    if (node === undefined) continue;
    nodes[i] = node;
    weights[i] = (down ? dr : 1 - dr) * (right ? dc : 1 - dc);
    total += weights[i];
  }
  if (total < 1e-6) return null;
  return { nodes, weights: weights.map((w) => w / total) };
}
