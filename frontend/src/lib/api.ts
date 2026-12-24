import type { Corridor, LngLat, Place, Plan, Route, TripRequest } from "../types";

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const MAX_PATH_POINTS = 300;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error("The server could not be reached. Check your connection and try again.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.error ?? `The server returned an error (${response.status}).`);
  return body as T;
}

function post<T>(path: string, body: unknown, signal: AbortSignal) {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

/** Free hosting sleeps when idle. Calling this on page load gives it a head start. */
export const wakeServer = () => request("/api/health").catch(() => undefined);

export const searchPlaces = (query: string, signal: AbortSignal) =>
  request<Place[]>(`/api/places?q=${encodeURIComponent(query)}`, { signal });

export const placeAt = (lat: number, lon: number, signal: AbortSignal) =>
  request<Place>(`/api/places/at?lat=${lat.toFixed(6)}&lon=${lon.toFixed(6)}`, { signal });

export const createPlan = (trip: TripRequest, signal: AbortSignal) =>
  post<Plan>("/api/plans", trip, signal);

export const fetchCorridor = (routes: Route[], signal: AbortSignal) =>
  post<Corridor>("/api/corridor", { paths: routes.map((r) => thin(routeLine(r))) }, signal);

export const routeLine = (route: Route): LngLat[] => route.segments.flatMap((s) => s.coordinates);

function thin(line: LngLat[]) {
  const step = Math.ceil(line.length / MAX_PATH_POINTS);
  return line.filter((_, i) => i % step === 0 || i === line.length - 1);
}
