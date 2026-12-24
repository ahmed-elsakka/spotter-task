import { useEffect, useState } from "react";
import { clock } from "../lib/format";
import { RISKS } from "../lib/risk";
import type { HeatLayer } from "../map/corridorRaster";
import type { Condition, Corridor, Plan, Route } from "../types";

const MAX_HOUR = 48;
const HOURS_PER_SECOND = 4;
const LAYERS: { key: HeatLayer; label: string }[] = [
  { key: "risk", label: "Overall risk" },
  { key: "wind", label: "Wind" },
  { key: "rain", label: "Rain" },
  { key: "snow", label: "Snow" },
];
const UNITS: Record<Condition, string> = { wind: "mph", rain: "in/hr", snow: "in/hr" };

interface Props {
  plan: Plan;
  route?: Route;
  corridor: Corridor | null;
  error: string;
  onRetry: () => void;
  hour: number;
  onHour: React.Dispatch<React.SetStateAction<number>>;
  layer: HeatLayer;
  onLayer: (layer: HeatLayer) => void;
}

export function ForecastBar({ plan, route, corridor, error, onRetry, hour, onHour, layer, onLayer }: Props) {
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    let previous = performance.now();
    let frame = requestAnimationFrame(function advance(now) {
      const elapsed = (now - previous) / 1000;
      previous = now;
      onHour((current) => Math.min(MAX_HOUR, current + elapsed * HOURS_PER_SECOND));
      frame = requestAnimationFrame(advance);
    });
    return () => cancelAnimationFrame(frame);
  }, [playing, onHour]);

  useEffect(() => {
    if (hour >= MAX_HOUR) setPlaying(false);
  }, [hour]);

  if (!corridor) {
    return (
      <section className="forecast forecast-empty" role="status">
        {error ? (
          <>
            <span>The heatmap could not load. {error}</span>
            <button onClick={onRetry}>Try again</button>
          </>
        ) : (
          "Loading the 48-hour heatmap…"
        )}
      </section>
    );
  }

  const time = clock((corridor.start + hour * 3600) * 1000, plan.timezone);
  return (
    <section className="forecast" aria-label="Forecast heatmap">
      <div className="forecast-row">
        <button
          className="play"
          aria-label={playing ? "Pause forecast" : "Play forecast"}
          onClick={() => {
            if (hour >= MAX_HOUR) onHour(0);
            setPlaying(!playing);
          }}
        >
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d={playing ? "M4 3h3v10H4zM9 3h3v10H9z" : "M4 2.5v11l9-5.5z"} />
          </svg>
        </button>
        <p className="forecast-time">
          <strong>{time}</strong>
          <span>{Math.round(hour) === 0 ? "Now" : `+${Math.round(hour)} h`}</span>
        </p>
        <div className="segmented" role="group" aria-label="Heatmap layer">
          {LAYERS.map(({ key, label }) => (
            <button key={key} aria-pressed={layer === key} onClick={() => onLayer(key)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="slider">
        <TripWindow corridor={corridor} route={route} />
        <input
          type="range"
          min={0}
          max={MAX_HOUR}
          step={0.25}
          value={hour}
          aria-label="Forecast time, hours from now"
          aria-valuetext={time}
          onChange={(event) => {
            setPlaying(false);
            onHour(Number(event.target.value));
          }}
        />
        <div className="ticks" aria-hidden="true">
          {[0, 12, 24, 36, 48].map((tick) => (
            <span key={tick}>{tick ? `+${tick} h` : "Now"}</span>
          ))}
        </div>
      </div>
      <ul className="legend">
        {RISKS.map(({ key, label, color }, level) => (
          <li key={key}>
            <i style={{ background: color }} />
            {label}
            {layer !== "risk" && <small>{range(plan.rules[layer], level, UNITS[layer])}</small>}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Marks the hours when the selected route is being driven. */
function TripWindow({ corridor, route }: { corridor: Corridor; route?: Route }) {
  if (!route) return null;
  const share = (eta: string) =>
    Math.min(1, Math.max(0, (Date.parse(eta) / 1000 - corridor.start) / 3600 / MAX_HOUR)) * 100;
  const from = share(route.checkpoints[0].eta);
  const to = share(route.checkpoints[route.checkpoints.length - 1].eta);
  if (from >= 100) return <p className="trip-window-note">This trip starts after the 48-hour heatmap ends.</p>;
  return (
    <div className="trip-window" aria-hidden="true">
      <i style={{ left: `${from}%`, width: `${Math.max(1, to - from)}%` }}>
        <span>Route {route.id} drive</span>
      </i>
    </div>
  );
}

function range(bounds: number[], level: number, unit: string) {
  if (level === 0) return `under ${bounds[0]} ${unit}`;
  const [from, to] = [bounds[level - 1], bounds[level]];
  if (to === undefined) return `${unit === "mph" ? "" : "over "}${from}${unit === "mph" ? "+" : ""} ${unit}`;
  return from === to ? "not used at this load" : `${from}–${to} ${unit}`;
}
