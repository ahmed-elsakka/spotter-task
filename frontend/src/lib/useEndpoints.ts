import { useCallback, useEffect, useRef, useState } from "react";
import type { Endpoint, Endpoints, Place } from "../types";
import { placeAt } from "./api";

const DEFAULTS: Endpoints = {
  origin: { label: "Chicago, IL", lat: 41.87819, lon: -87.62979, country: "US" },
  destination: { label: "Denver, CO", lat: 39.73924, lon: -104.99025, country: "US" },
};
const NO_STATUS: Record<Endpoint, string> = { origin: "", destination: "" };

/** The trip's origin and destination, set either from the search boxes or by clicking the map. */
export function useEndpoints() {
  const [places, setPlaces] = useState(DEFAULTS);
  const [picking, setPicking] = useState<Endpoint | null>(null);
  const [status, setStatus] = useState(NO_STATUS);
  const lookups = useRef<Partial<Record<Endpoint, AbortController>>>({});

  const setPlace = useCallback((endpoint: Endpoint, place: Place | null) => {
    // Whatever was set last wins over an address lookup that is still running.
    lookups.current[endpoint]?.abort();
    setPlaces((current) => ({ ...current, [endpoint]: place }));
    setStatus((current) => ({ ...current, [endpoint]: "" }));
  }, []);

  const pick = useCallback(
    async (endpoint: Endpoint, lat: number, lon: number) => {
      setPicking(null);
      // Show the point at once; its address replaces the coordinates when it arrives.
      setPlace(endpoint, { label: `${lat.toFixed(4)}, ${lon.toFixed(4)}`, lat, lon });
      const { signal } = (lookups.current[endpoint] = new AbortController());
      setStatus((current) => ({ ...current, [endpoint]: "Finding the address…" }));
      try {
        const place = await placeAt(lat, lon, signal);
        if (!signal.aborted) setPlace(endpoint, place);
      } catch (error) {
        if (signal.aborted) return;
        setPlace(endpoint, null);
        setStatus((current) => ({ ...current, [endpoint]: (error as Error).message }));
      }
    },
    [setPlace],
  );

  useEffect(() => {
    if (!picking) return;
    const cancel = (event: KeyboardEvent) => event.key === "Escape" && setPicking(null);
    window.addEventListener("keydown", cancel);
    return () => window.removeEventListener("keydown", cancel);
  }, [picking]);

  return { places, setPlace, picking, setPicking, pick, status };
}
