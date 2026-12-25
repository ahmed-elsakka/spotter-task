import { memo } from "react";
import { clock, duration, miles } from "../lib/format";
import { RISKS, riskColor, riskLabel } from "../lib/risk";
import type { Route } from "../types";
import { RiskBadge } from "./RiskBadge";

interface Props {
  route: Route;
  recommended: boolean;
  selected: boolean;
  onSelect: (id: string) => void;
}

export const RouteCard = memo(function RouteCard({ route, recommended, selected, onSelect }: Props) {
  const arrival = route.checkpoints[route.checkpoints.length - 1];
  const risky = RISKS.filter(({ key }) => key !== "low" && route.miles_by_risk[key] >= 0.5).reverse();
  return (
    <button className="card" aria-pressed={selected} onClick={() => onSelect(route.id)}>
      <span className="card-top">
        <span className="route-id">{route.id}</span>
        <span className="card-title">
          <strong>{duration(route.duration_s)}</strong>
          <span>
            {miles(route.distance_miles)}
            {route.via && ` via ${route.via}`}
          </span>
        </span>
        {recommended && <span className="best">Recommended</span>}
      </span>
      <span className="strip" role="img" aria-label={`Risk along the route: worst is ${riskLabel[route.worst_risk]}`}>
        {route.checkpoints.map((c) => (
          <i key={c.mile} style={{ flexGrow: c.miles_covered, background: riskColor[c.risk] }} />
        ))}
      </span>
      <span className="card-risks">
        {risky.length ? (
          risky.map(({ key }) => (
            <span key={key}>
              <RiskBadge risk={key} /> {miles(Math.max(1, route.miles_by_risk[key]))}
            </span>
          ))
        ) : (
          <span>
            <RiskBadge risk="low" /> All checkpoints in this route
          </span>
        )}
      </span>
      <span className="card-foot">
        <span>Arrives {clock(arrival.eta, arrival.timezone)}</span>
        <span>
          Average risk <RiskBadge risk={route.average_risk_level} />
        </span>
      </span>
    </button>
  );
});
