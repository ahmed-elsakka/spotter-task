import { clock } from "../lib/format";
import type { Checkpoint } from "../types";
import { RiskBadge } from "./RiskBadge";

export function CheckpointDetails({ checkpoint: c }: { checkpoint: Checkpoint }) {
  return (
    <div className="details">
      <p className="details-head">
        <strong>Mile {Math.round(c.mile)}</strong> <RiskBadge risk={c.risk} />
      </p>
      <p>Arrive {clock(c.eta, c.timezone)}</p>
      <dl>
        <dt>Wind</dt>
        <dd>
          {Math.round(c.wind_mph)} mph, gusts {Math.round(c.gust_mph)}
        </dd>
        <dt>Rain</dt>
        <dd>{c.rain_in_hr.toFixed(2)} in/hr</dd>
        <dt>Snow</dt>
        <dd>{c.snow_in_hr.toFixed(1)} in/hr</dd>
      </dl>
      {c.drivers.length > 0 && (
        <p className="details-why">
          Caused by {c.drivers.join(" and ")}
          {c.raised_by_load && ", raised by the load weight"}.
        </p>
      )}
    </div>
  );
}
