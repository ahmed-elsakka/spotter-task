import { memo, useEffect, useRef } from "react";
import { clock } from "../lib/format";
import type { Checkpoint, Route } from "../types";
import { RiskBadge } from "./RiskBadge";

interface Props {
  route: Route;
  interval: number;
  focused: number | null;
  onFocus: (index: number) => void;
}

export const CheckpointList = memo(function CheckpointList({ route, interval, focused, onFocus }: Props) {
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (focused !== null) list.current?.children[focused]?.scrollIntoView({ block: "nearest" });
  }, [focused]);

  return (
    <section className="checkpoints">
      <h2>Route {route.id} checkpoints</h2>
      <p>Every {interval} miles, with the weather at arrival.</p>
      <ol ref={list}>
        {route.checkpoints.map((checkpoint, index) => (
          <li key={checkpoint.mile}>
            <button aria-pressed={focused === index} onClick={() => onFocus(index)}>
              <span className="mile">{Math.round(checkpoint.mile)} mi</span>
              <span className="when">
                {clock(checkpoint.eta, checkpoint.timezone)}
                <small>
                  {weatherSummary(checkpoint).map((part) => (
                    <span key={part}>{part}</span>
                  ))}
                </small>
              </span>
              <RiskBadge risk={checkpoint.risk} />
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
});

function weatherSummary(c: Checkpoint) {
  const parts = [`Wind ${Math.round(c.wind_mph)} mph`];
  if (c.rain_in_hr >= 0.01) parts.push(`Rain ${c.rain_in_hr.toFixed(2)} in/hr`);
  if (c.snow_in_hr >= 0.05) parts.push(`Snow ${c.snow_in_hr.toFixed(1)} in/hr`);
  return parts;
}
