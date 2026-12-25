export type RiskKey = "low" | "moderate" | "high" | "severe" | "no_travel";
export type Condition = "wind" | "rain" | "snow";
export type LngLat = [number, number];

export interface Place {
  label: string;
  lat: number;
  lon: number;
  /** Two-letter code. Missing until the address of a point picked on the map is known. */
  country?: string;
}

export type Endpoint = "origin" | "destination";
export type Endpoints = Record<Endpoint, Place | null>;

export interface TripRequest {
  origin: Place;
  destination: Place;
  departure: string;
  load_lb: number;
  interval_miles: number;
}

export interface Checkpoint {
  mile: number;
  miles_covered: number;
  lat: number;
  lon: number;
  eta: string;
  timezone: string;
  risk: RiskKey;
  drivers: Condition[];
  raised_by_load: boolean;
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
}

export interface Route {
  id: string;
  rank: number;
  via: string;
  distance_miles: number;
  duration_s: number;
  worst_risk: RiskKey;
  /** 0 (Low) to 4 (No Travel). Routes are ranked on this, and shown as the nearest level. */
  average_risk: number;
  average_risk_level: RiskKey;
  miles_by_risk: Record<RiskKey, number>;
  /** One line per checkpoint, in the same order. */
  segments: { risk: RiskKey; coordinates: LngLat[] }[];
  checkpoints: Checkpoint[];
}

/** Lower bounds of Moderate, High, Severe and No Travel, after the load rules. */
export type Rules = Record<Condition, number[]>;

export interface Plan {
  data_mode: "live" | "demo";
  departure: string;
  timezone: string;
  load_lb: number;
  interval_miles: number;
  rules: Rules;
  notices: string[];
  recommendation: {
    route_id: string;
    can_travel: boolean;
    headline: string;
    reasons: string[];
  };
  routes: Route[];
}

export interface Corridor {
  grid: {
    lat0: number;
    lon0: number;
    d_lat: number;
    d_lon: number;
    rows: number;
    cols: number;
    half_width_miles: number;
    /** Position (row * cols + col) of each node that has a forecast. */
    index: number[];
  };
  /** Unix seconds of the first hour. */
  start: number;
  hours: number;
  /** One row per node, one value per hour. */
  wind: number[][];
  rain: number[][];
  snow: number[][];
}
