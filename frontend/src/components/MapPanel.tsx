import { useEffect, useState } from "react";
import type { HeatLayer } from "../map/corridorRaster";
import type { Corridor, Plan } from "../types";
import { ForecastBar } from "./ForecastBar";
import { RouteMap } from "./RouteMap";

interface Props {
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
export function MapPanel({ plan, corridor, corridorError, onRetryCorridor, ...map }: Props) {
  const [hour, setHour] = useState(0);
  const [layer, setLayer] = useState<HeatLayer>("risk");
  useEffect(() => setHour(0), [plan]);

  return (
    <main className="map-panel">
      <RouteMap plan={plan} corridor={corridor} hour={hour} layer={layer} {...map} />
      {plan && (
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
    </main>
  );
}
