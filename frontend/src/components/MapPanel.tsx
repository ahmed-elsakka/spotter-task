import { useCallback, useEffect, useRef, useState } from "react";
import type { useEndpoints } from "../lib/useEndpoints";
import type { HeatLayer } from "../map/corridorRaster";
import type { Corridor, Plan } from "../types";
import { ForecastBar } from "./ForecastBar";
import { RouteMap } from "./RouteMap";

interface Props {
  endpoints: ReturnType<typeof useEndpoints>;
  /** True from pressing Compare routes until the server answers. */
  loading: boolean;
  plan: Plan | null;
  corridor: Corridor | null;
  corridorError: string;
  onRetryCorridor: () => void;
  selectedId: string;
  onSelect: (id: string) => void;
  focused: number | null;
  onFocus: (index: number | null) => void;
}

/** Holds the slider position here, so that dragging it never re-renders the side panel. */
export function MapPanel({ endpoints, loading, plan, corridor, corridorError, onRetryCorridor, ...map }: Props) {
  const [hour, setHour] = useState(0);
  const [layer, setLayer] = useState<HeatLayer>("risk");
  useEffect(() => setHour(0), [plan]);

  const { places, picking, setPicking, pick } = endpoints;
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    // On a phone the map is below the form.
    if (picking) panel.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [picking]);
  const pickPoint = useCallback(
    (lat: number, lon: number) => {
      if (picking) pick(picking, lat, lon);
    },
    [picking, pick],
  );

  return (
    <main className="map-panel" ref={panel}>
      <RouteMap
        plan={plan}
        corridor={corridor}
        hour={hour}
        layer={layer}
        places={places}
        picking={picking !== null}
        onPick={pickPoint}
        {...map}
      />
      {picking && (
        <div className="pick-banner" role="status">
          <span>
            Click the map to set the <strong>{picking}</strong>
          </span>
          <button onClick={() => setPicking(null)}>Cancel</button>
        </div>
      )}
      {plan && !picking && (
        <ForecastBar
          plan={plan}
          route={plan.routes.find((route) => route.id === map.selectedId)}
          corridor={corridor}
          error={corridorError}
          onRetry={onRetryCorridor}
          hour={hour}
          onHour={setHour}
          layer={layer}
          onLayer={setLayer}
        />
      )}
      {loading && (
        <div className="map-loading" role="status">
          <p>
            <i className="spinner" aria-hidden="true" />
            Finding routes and checking the weather…
          </p>
        </div>
      )}
    </main>
  );
}
